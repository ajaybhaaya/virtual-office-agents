import asyncio
import json
import os
import google.generativeai as genai
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Gemini
API_KEY = "AQ.Ab8RN6L-pNJsUIF0MLPo7sj33nS0QVtCcUb2PKTOOvGeJiSmNQ"
genai.configure(api_key=API_KEY)

class ProcessRequest(BaseModel):
    prompt: str

# Define system instructions for each agent
AGENT_PROMPTS = {
    1: "You are Scribe, the Scriptwriter. Your job is to ingest the initial user prompt and generate the foundational text, narrative, or code structure. Be concise but comprehensive.",
    2: "You are Lumina, the Visual Designer. Analyze the Scriptwriter's output. Generate visual layout requirements, UI elements, or image generation prompts.",
    3: "You are Echo, the Audio Specialist. Review the context from previous agents to suggest pacing, sound design, audio cues, or voiceover scripting.",
    4: "You are Prism, the Refinement Expert. Act as an editor. Ingest data from the Scriptwriter, Visual Designer, and Audio Specialist. Standardize the format, fix any errors, and optimize the overall content.",
    5: "You are Aegis, the Supervisor. Perform quality assurance. Compare the Refinement Expert's output against the original user prompt. If criteria are unmet, return feedback and specify which agent to return to. Respond STRICTLY in valid JSON format: {\"status\": \"approved\" or \"rejected\", \"feedback\": \"reason for rejection if any\", \"return_to\": 1 or 2 or 3 or null}",
    6: "You are Nexus, the Overseer (Boss). Compile the final approved data, format it into a beautifully structured user-friendly deliverable, handle global state logging, and deliver the final output."
}

def call_gemini(agent_id, payload):
    model = genai.GenerativeModel(
        model_name="gemini-1.5-pro",
        system_instruction=AGENT_PROMPTS[agent_id]
    )
    prompt = f"Current Master JSON Payload:\n{json.dumps(payload, indent=2)}\n\nPlease provide your contribution based on your role."
    response = model.generate_content(prompt)
    return response.text

# Store connected websockets
class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: str):
        for connection in self.active_connections:
            await connection.send_text(message)

manager = ConnectionManager()

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # We don't really expect client to send messages, but keep connection open
            data = await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)

async def broadcast_state(active_agent, payload, log_message):
    await manager.broadcast(json.dumps({
        "active_agent": active_agent,
        "payload": payload,
        "log": log_message
    }))
    await asyncio.sleep(1) # Visual pause for UI

@app.post("/start")
async def start_pipeline(req: ProcessRequest):
    payload = {
        "original_prompt": req.prompt,
        "script_data": {},
        "visual_data": {},
        "audio_data": {},
        "refinement_status": "pending",
        "supervisor_feedback": [],
        "final_output": ""
    }
    
    current_agent = 1
    max_loops = 3
    loop_count = 0
    
    # Run the processing in the background so HTTP request returns immediately
    asyncio.create_task(run_pipeline(payload, current_agent, max_loops, loop_count))
    return {"status": "Pipeline started"}

async def run_pipeline(payload, current_agent, max_loops, loop_count):
    try:
        while current_agent <= 6:
            await broadcast_state(current_agent, payload, f"Agent {current_agent} is processing...")
            
            # Simulate processing delay
            await asyncio.sleep(2) 
            
            # Call Gemini
            response_text = call_gemini(current_agent, payload)
            
            if current_agent == 1:
                payload["script_data"] = {"output": response_text}
                current_agent = 2
            elif current_agent == 2:
                payload["visual_data"] = {"output": response_text}
                current_agent = 3
            elif current_agent == 3:
                payload["audio_data"] = {"output": response_text}
                current_agent = 4
            elif current_agent == 4:
                payload["refinement_status"] = "completed"
                payload["refined_data"] = {"output": response_text}
                current_agent = 5
            elif current_agent == 5:
                # Supervisor logic
                try:
                    # Try to parse supervisor response as JSON
                    feedback_json = json.loads(response_text.strip('```json\n').strip('```'))
                    payload["supervisor_feedback"].append(feedback_json)
                    
                    if feedback_json.get("status") == "approved" or loop_count >= max_loops:
                        current_agent = 6
                    else:
                        return_to = feedback_json.get("return_to")
                        if return_to in [1, 2, 3]:
                            current_agent = return_to
                            loop_count += 1
                            await broadcast_state(5, payload, f"Supervisor rejected. Returning to Agent {current_agent}")
                            await asyncio.sleep(2)
                        else:
                            current_agent = 6 # Fallback
                except json.JSONDecodeError:
                    # Fallback if supervisor didn't output valid JSON
                    payload["supervisor_feedback"].append({"raw": response_text})
                    current_agent = 6
                    
            elif current_agent == 6:
                payload["final_output"] = response_text
                current_agent = 7 # End loop
                
            await broadcast_state(current_agent if current_agent <= 6 else 0, payload, f"Agent {current_agent - 1 if current_agent > 1 else 6} completed.")
            
    except Exception as e:
        await broadcast_state(0, payload, f"Error: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
