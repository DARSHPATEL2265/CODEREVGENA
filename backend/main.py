from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from groq import Groq
import os
import re
from dotenv import load_dotenv

# 1. Load Environment Variables
load_dotenv()
api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError("GROQ_API_KEY not found in .env file")

client = Groq(api_key=api_key)

app = FastAPI()

# 2. Configuration
MODEL = "llama-3.3-70b-versatile"
TEMPERATURE = 0.3
MAX_TOKENS = 2000

# 3. Request Data Model
class CodeReviewRequest(BaseModel):
    code: str
    language: str
    focus_areas: list[str]

# 4. Helper Function to Count Issues
def parse_severity_counts(text):
    counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    # Regex to find sections and count bullet points inside them
    sections = {
        "critical": r"### Critical Issues.*?(?=###|\Z)",
        "high": r"### High Priority.*?(?=###|\Z)",
        "medium": r"### Medium Priority.*?(?=###|\Z)",
        "low": r"### Low Priority.*?(?=###|\Z)"
    }
    
    for level, pattern in sections.items():
        match = re.search(pattern, text, re.DOTALL)
        if match:
            # Count lines starting with -, *, or •
            counts[level] = len(re.findall(r"^\s*[-*•]", match.group(0), re.MULTILINE))
    return counts

# 5. Routes
@app.get("/", response_class=HTMLResponse)
async def serve_login():
    """Serves the login page at localhost:8000"""
    try:
        with open("../frontend/login.html", "r", encoding='utf-8') as f:
            return HTMLResponse(content=f.read())
    except FileNotFoundError:
        return HTMLResponse(content="<h1>Error: frontend/login.html not found</h1>")

@app.get("/app", response_class=HTMLResponse)
async def serve_app():
    """Serves the main tool at localhost:8000/app"""
    try:
        with open("../frontend/index.html", "r", encoding='utf-8') as f:
            return HTMLResponse(content=f.read())
    except FileNotFoundError:
        return HTMLResponse(content="<h1>Error: frontend/index.html not found</h1>")

@app.post("/api/review")
async def review_code(request: CodeReviewRequest):
    if not request.code.strip():
        raise HTTPException(status_code=400, detail="Code cannot be empty")
    
    focus_str = ", ".join(request.focus_areas)
    
    # Prompt Engineering
    prompt = f"""You are an expert Senior Code Reviewer. Analyze this {request.language} code focusing on: {focus_str}.
    
    STRICT RESPONSE FORMAT REQUIRED:
    
    ## Overall Assessment
    (Brief summary of code quality)

    ## Issues Found
    ### Critical Issues
    - (List bugs that break code or cause crashes)
    ### High Priority
    - (List major performance or security risks)
    ### Medium Priority
    - (List maintainability issues)
    ### Low Priority
    - (List minor style/formatting issues)

    ## Refactored Code
    (Provide the full corrected code block)

    Code to review:
    {request.code}"""
    
    try:
        chat_completion = client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model=MODEL,
            temperature=TEMPERATURE,
            max_tokens=MAX_TOKENS
        )
        
        review_text = chat_completion.choices[0].message.content
        counts = parse_severity_counts(review_text)
        
        return {
            "review": review_text,
            "counts": counts
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    print("Starting server at http://127.0.0.1:8000")
    uvicorn.run(app, host="127.0.0.1", port=8000)