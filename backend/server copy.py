from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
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

grok_api_key = os.getenv("XAI_API_KEY")

GROK_BASE_URL = "https://api.x.ai/v1"
GROK_ENABLED = False
GROK_MODEL = "grok-4-1-fast-reasoning"
MAX_TURNS = 30


grok_client = AsyncOpenAI(base_url=GROK_BASE_URL, api_key=grok_api_key)

# Load environment variables
load_dotenv(override=True)

app = FastAPI()

# Configure CORS
origins = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize OpenAI client
client = OpenAI()



PERSONALITY = prompt()


# Request/Response models
class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None


class ChatResponse(BaseModel):
    response: str
    session_id: str


@app.get("/")
async def root():
    return {"message": "AI Digital Twin API"}


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    try:
        # Generate session ID if not provided
        session_id = request.session_id or str(uuid.uuid4())

        # Create system message with personality
        # NOTE: No memory - each request is independent!
        if GROK_ENABLED:
            model = OpenAIChatCompletionsModel(model=GROK_MODEL, openai_client=grok_client)
        else:
            model ="gpt-4o-mini" #  "gpt-5-nano"# 
            
        agent = Agent(name="Chater", instructions=PERSONALITY, model=model)
        with trace("Chating trace without memory"):
            result = Runner.run_streamed(agent, request.message)
            # print(result.final_output)
            async for event in result.stream_events():
                if event.type == "raw_response_event" and isinstance(event.data, ResponseTextDeltaEvent):
                    
                    #print(event.data.delta, end="", flush=True)
                    txt += event.data.delta
            return ChatResponse(
                response=txt, 
                session_id=session_id
            )
            

        """ 
        messages = [
            {"role": "system", "content": PERSONALITY},
            {"role": "user", "content": request.message},
        ]

        # Call OpenAI API
        response = client.chat.completions.create(
            model="gpt-4o-mini", 
            messages=messages
        )

        return ChatResponse(
            response=response.choices[0].message.content, 
            session_id=session_id
        )
        """

    except Exception as e:
        import traceback
        print(f"Error in /chat endpoint: {e}")
        print(traceback.format_exc())  # This prints the full stack trace
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)