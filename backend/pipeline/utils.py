import time
import random

def generate_content_with_retry(client, model: str, contents: str, config: dict, max_retries: int = 5, initial_delay: float = 3.0):
    """
    Wraps Gemini client generate_content calls with exponential backoff and jitter
    to handle 429 RESOURCE_EXHAUSTED rate limits.
    """
    delay = initial_delay
    for attempt in range(max_retries):
        try:
            return client.models.generate_content(
                model=model,
                contents=contents,
                config=config
            )
        except Exception as e:
            err_str = str(e)
            is_rate_limit = (
                "429" in err_str or 
                "RESOURCE_EXHAUSTED" in err_str or 
                "quota" in err_str.lower() or 
                "limit" in err_str.lower()
            )
            
            if is_rate_limit and attempt < max_retries - 1:
                # Add jitter
                sleep_time = delay + random.uniform(0.1, 1.0)
                print(f"[Gemini Client] Rate limit hit (429). Retrying in {sleep_time:.2f}s... (Attempt {attempt+1}/{max_retries})")
                time.sleep(sleep_time)
                delay *= 2  # Exponential backoff
            else:
                raise e
