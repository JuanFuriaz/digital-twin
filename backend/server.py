from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from openai import OpenAI
import os
from dotenv import load_dotenv
from typing import Optional
import uuid
from openai import AsyncOpenAI
from openai.types.responses import ResponseTextDeltaEvent
from agents import Agent, Runner, trace, OpenAIChatCompletionsModel
from context import prompt
from typing import Optional, List, Dict
import json
import boto3
from botocore.exceptions import ClientError

# Load environment variables
load_dotenv(override=True)

# Initialize Grok client
grok_api_key = os.getenv("XAI_API_KEY")
GROK_BASE_URL = "https://api.x.ai/v1"
GROK_ENABLED = os.getenv("GROK_ENABLED", "false").lower() == "true"
GROK_MODEL = os.getenv("GROK_MODEL", "grok-4-1-fast-reasoning")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
MAX_TURNS = 30
grok_client = AsyncOpenAI(base_url=GROK_BASE_URL, api_key=grok_api_key)


app = FastAPI()

# Configure CORS
origins = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],  # Required for SSE
)

# Initialize OpenAI client
client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
# Load personality prompt
PERSONALITY = prompt()

# Memory storage configuration
USE_S3 = os.getenv("USE_S3", "false").lower() == "true"
S3_BUCKET = os.getenv("S3_BUCKET", "")
MEMORY_DIR = os.getenv("MEMORY_DIR", "../memory")

# Initialize S3 client if needed
if USE_S3:
    s3_client = boto3.client("s3")

# Memory management functions
def get_memory_path(session_id: str) -> str:
    return f"{session_id}.json"

# Memory functions
def load_conversation(session_id: str) -> List[Dict]:
    """Load conversation history from file"""
    if USE_S3:
        try:
            response = s3_client.get_object(Bucket=S3_BUCKET, Key=get_memory_path(session_id))
            return json.loads(response["Body"].read().decode("utf-8"))
        except ClientError as e:
            if e.response["Error"]["Code"] == "NoSuchKey":
                return []
            raise
    else:
        # Local file storage
        file_path = os.path.join(MEMORY_DIR, get_memory_path(session_id))
        if os.path.exists(file_path):
            with open(file_path, "r") as f:
                return json.load(f)
        return []

def save_conversation(session_id: str, messages: List[Dict]):
    """Save conversation history to storage"""
    if USE_S3:
        s3_client.put_object(
            Bucket=S3_BUCKET,
            Key=get_memory_path(session_id),
            Body=json.dumps(messages, indent=2),
            ContentType="application/json",
        )
    else:
        # Local file storage
        os.makedirs(MEMORY_DIR, exist_ok=True)
        file_path = os.path.join(MEMORY_DIR, get_memory_path(session_id))
        with open(file_path, "w") as f:
            json.dump(messages, f, indent=2)


# Request/Response models
class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None


class ChatResponse(BaseModel):
    response: str
    session_id: str

@app.get("/")
async def root():
    return {
        "message": "AI Digital Twin API",
        "memory_enabled": True,
        "storage": "S3" if USE_S3 else "local",
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy", "use_s3": USE_S3}


@app.get("/conversation/{session_id}")
async def get_conversation(session_id: str):
    """Retrieve conversation history"""
    try:
        conversation = load_conversation(session_id)
        return {"session_id": session_id, "messages": conversation}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    try:
        # Generate session ID if not provided
        session_id = request.session_id or str(uuid.uuid4())
        # Load conversation history
        conversation = load_conversation(session_id)
        input_messages = conversation + [{"role": "user", "content": request.message}]
        
        # Create system message with personality
        if GROK_ENABLED:
            model = OpenAIChatCompletionsModel(model=GROK_MODEL, openai_client=grok_client)
        else:
            model = OPENAI_MODEL #  "gpt-5-nano"# 
            
        agent = Agent(name="Chater", instructions=PERSONALITY, model=model)
        with trace("Chating trace with memory"):
            result = Runner.run_streamed(agent, input_messages)

            txt = ""
            async for event in result.stream_events():
                if event.type == "raw_response_event" and isinstance(event.data, ResponseTextDeltaEvent):
                    #print(event.data.delta, end="", flush=True)
                    txt += event.data.delta
                    
            # Update conversation history
            conversation.append({"role": "user", "content": request.message})
            conversation.append({"role": "assistant", "content": txt})
            
            # Save updated conversation
            save_conversation(session_id, conversation)
        
            
            return ChatResponse(
                response=txt, 
                session_id=session_id
            )
            

    except Exception as e:
        import traceback
        print(f"Error in /chat endpoint: {e}")
        print(traceback.format_exc())  # This prints the full stack trace
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/chat/stream")
async def chat_stream(request: ChatRequest):
    """Stream LLM responses as Server-Sent Events"""
    async def generate():
        try:
            # Generate session ID if not provided
            session_id = request.session_id or str(uuid.uuid4())

            # Send session_id first
            yield f"event: session\ndata: {json.dumps({'session_id': session_id})}\n\n"

            # Load conversation history
            conversation = load_conversation(session_id)
            input_messages = conversation + [{"role": "user", "content": request.message}]

            # Setup agent
            if GROK_ENABLED:
                model = OpenAIChatCompletionsModel(model=GROK_MODEL, openai_client=grok_client)
            else:
                model = OPENAI_MODEL

            agent = Agent(name="Chater", instructions=PERSONALITY, model=model)

            # Stream responses
            with trace("Chating trace with memory (streaming)"):
                result = Runner.run_streamed(agent, input_messages)

                full_response = ""
                async for event in result.stream_events():
                    if event.type == "raw_response_event" and isinstance(event.data, ResponseTextDeltaEvent):
                        delta = event.data.delta
                        full_response += delta
                        # Stream delta to client
                        yield f"event: delta\ndata: {json.dumps({'content': delta})}\n\n"

                # Save conversation
                conversation.append({"role": "user", "content": request.message})
                conversation.append({"role": "assistant", "content": full_response})
                save_conversation(session_id, conversation)

                # Signal completion
                yield f"event: done\ndata: {json.dumps({'message': 'complete'})}\n\n"

        except Exception as e:
            # Send error event
            yield f"event: error\ndata: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        }
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)