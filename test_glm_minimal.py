#!/usr/bin/env python3
"""
Minimal validation script for GLM API calls.
Tests the ZaiClient with disabled retries to verify rate limit behavior.
"""

import json
import os
import sys
import time
from pathlib import Path
import re

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent / "backend"))

# Load .env file from backend directory
from dotenv import load_dotenv
env_path = Path(__file__).parent / "backend" / ".env"
load_dotenv(env_path)

from zai import ZaiClient

# ============================================================================
# GLOBAL CONFIGURATION - System and User Prompts
# ============================================================================

SYSTEM_PROMPT = (
    "You are a music control planner. Output strict JSON only with keys tools and final_text. "
    "tools must be array of allowed tool names. allowed tools: "
    "next_track, previous_track, pause_playback, start_playback, generate_recommendations, save_recommendation_set."
)

# Test cases: (user_input, description)
TEST_CASES = [
    ("播放", "Play command"),
    ("下一首", "Next track"),
    ("推荐歌曲", "Recommend songs"),
    ("你好", "Hello (not a music command)"),
]

MAX_TOKENS = 1024

# ============================================================================
# MINIMAL TEST FUNCTION
# ============================================================================

def test_glm_call(user_text: str, description: str) -> None:
    """Test a single GLM API call with disabled retries."""
    print(f"\n{'='*70}")
    print(f"Test: {description}")
    print(f"User Input: {user_text}")
    print(f"{'='*70}")
    
    api_key = os.getenv("ZAI_API_KEY")
    if not api_key:
        print("❌ ERROR: ZAI_API_KEY not set in environment")
        return
    
    model = os.getenv("ZAI_MODEL", "glm-4.7-flash")
    
    # Initialize client with retries disabled (critical for our fix)
    client = ZaiClient(api_key=api_key, max_retries=0)
    
    start_time = time.time()
    try:
        print(f"[{time.time():.2f}] Sending request to {model}...")
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_text},
            ],
            temperature=0.1,
            max_tokens=MAX_TOKENS,
        )
        
        elapsed = time.time() - start_time
        print(f"[{elapsed:.2f}s] ✅ Success!")
        
        # Parse response
        message = response.choices[0].message
        content = message.content or ""
        reasoning_content = getattr(message, "reasoning_content", None) or ""
        print(f"Finish Reason: {getattr(response.choices[0], 'finish_reason', None)}")
        print(f"Content Length: {len(content)}")
        print(f"Reasoning Length: {len(reasoning_content)}")
        print(f"\nRaw Response:\n{content}")

        def extract_json_text(text: str) -> str:
            stripped = text.strip()
            fenced = re.search(r"```(?:json)?\s*(.*?)\s*```", stripped, re.DOTALL | re.IGNORECASE)
            if fenced:
                return fenced.group(1).strip()
            if stripped.startswith("{") and stripped.endswith("}"):
                return stripped
            start = stripped.find("{")
            end = stripped.rfind("}")
            if start != -1 and end != -1 and end > start:
                return stripped[start : end + 1].strip()
            return stripped

        try:
            source_text = content.strip() or reasoning_content.strip()
            json_text = extract_json_text(source_text)
            parsed = json.loads(json_text)
            print(f"\n✅ Parsed JSON:")
            print(f"  tools: {parsed.get('tools')}")
            print(f"  final_text: {parsed.get('final_text')}")
            if not content.strip() and reasoning_content.strip():
                print("\n⚠️  Final assistant content was empty; parsed JSON from reasoning_content only.")
        except json.JSONDecodeError as e:
            print(f"\n⚠️  Failed to parse response as JSON: {e}")
            print(f"Extracted text was:\n{extract_json_text(content or reasoning_content)}")
            if not content.strip():
                print(f"Full response object: {response!r}")
            
    except Exception as exc:
        elapsed = time.time() - start_time
        error_str = str(exc)
        error_type = type(exc).__name__
        
        print(f"[{elapsed:.2f}s] ❌ Error: {error_type}")
        print(f"Message: {error_str}")
        
        # Check if it's a rate limit error
        if "429" in error_str or "Rate limit" in error_str or "APIReachLimitError" in error_type:
            print(f"\n⚠️  Rate limit (429) detected!")
            print(f"This is expected if z.ai quota is exhausted.")
        else:
            print(f"\nUnexpected error type. Full traceback:")
            import traceback
            traceback.print_exc()


def main():
    """Run all test cases."""
    print("\n" + "="*70)
    print("GLM Minimal Validation Test")
    print("="*70)
    print(f"Model: {os.getenv('ZAI_MODEL', 'glm-4.7-flash')}")
    print(f"API Key: {'✅ Set' if os.getenv('ZAI_API_KEY') else '❌ Not set'}")
    print(f"SDK Retry Policy: Disabled (max_retries=0)")
    
    for user_input, description in TEST_CASES:
        test_glm_call(user_input, description)
        time.sleep(0.5)  # Small delay between tests
    
    print("\n" + "="*70)
    print("Test Complete")
    print("="*70)


if __name__ == "__main__":
    main()
