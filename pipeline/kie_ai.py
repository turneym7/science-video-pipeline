"""Kie AI Nano Banana image generation integration."""

import time
from pathlib import Path

import requests

from .config import get_config


class KieAIGenerator:
    """Generates whiteboard-style images using Kie AI Nano Banana 2 API."""

    API_URL = "https://api.kie.ai/api/v1/jobs/createTask"
    TASK_URL = "https://api.kie.ai/api/v1/jobs/getTaskDetails"

    def __init__(self, api_key: str, model: str = "nano-banana-2",
                 aspect_ratio: str = "16:9", resolution: str = "2K"):
        self.api_key = api_key
        self.model = model
        self.aspect_ratio = aspect_ratio
        self.resolution = resolution
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

    def _create_task(self, prompt: str) -> str:
        """Create an image generation task. Returns task ID."""
        payload = {
            "model": self.model,
            "input": {
                "prompt": prompt,
                "image_input": [],
                "aspect_ratio": self.aspect_ratio,
                "resolution": self.resolution,
                "output_format": "png",
            },
        }

        response = requests.post(self.API_URL, json=payload, headers=self.headers, timeout=30)
        response.raise_for_status()
        data = response.json()

        if data.get("code") != 200:
            raise RuntimeError(f"Kie AI error: {data.get('msg', 'Unknown error')}")

        task_id = data.get("data", {}).get("taskId")
        if not task_id:
            raise RuntimeError(f"No task ID returned: {data}")
        return task_id

    def _poll_task(self, task_id: str, max_wait: int = 120, poll_interval: int = 3) -> str:
        """Poll for task completion. Returns image URL."""
        elapsed = 0
        while elapsed < max_wait:
            response = requests.post(
                self.TASK_URL,
                json={"taskId": task_id},
                headers=self.headers,
                timeout=30,
            )
            response.raise_for_status()
            data = response.json()

            status = data.get("data", {}).get("status", "")

            if status == "completed" or status == "success":
                # Extract image URL from output
                output = data.get("data", {}).get("output", {})
                image_url = None
                if isinstance(output, dict):
                    image_url = output.get("image_url") or output.get("url")
                    if not image_url and "images" in output:
                        images = output["images"]
                        if isinstance(images, list) and len(images) > 0:
                            image_url = images[0] if isinstance(images[0], str) else images[0].get("url")
                if not image_url:
                    # Try to find URL anywhere in the output
                    output_str = str(data.get("data", {}))
                    import re
                    urls = re.findall(r'https?://[^\s\'"]+\.png|https?://[^\s\'"]+\.jpg|https?://[^\s\'"]+\.jpeg', output_str)
                    if urls:
                        image_url = urls[0]

                if not image_url:
                    raise RuntimeError(f"Task completed but no image URL found: {data}")
                return image_url

            elif status == "failed" or status == "error":
                raise RuntimeError(f"Task failed: {data.get('data', {}).get('error', 'Unknown error')}")

            time.sleep(poll_interval)
            elapsed += poll_interval

        raise TimeoutError(f"Task {task_id} did not complete within {max_wait}s")

    def generate(self, prompt: str, output_path: Path, max_retries: int = 3) -> Path:
        """Generate an image from a prompt. Returns path to saved file."""
        output_path = output_path.with_suffix(".png")

        for attempt in range(max_retries):
            try:
                print(f"    Creating Kie AI task...")
                task_id = self._create_task(prompt)
                print(f"    Waiting for generation (task: {task_id})...")
                image_url = self._poll_task(task_id)

                # Download the image
                img_response = requests.get(image_url, timeout=60)
                img_response.raise_for_status()

                with open(output_path, "wb") as f:
                    f.write(img_response.content)

                return output_path

            except Exception as e:
                if attempt < max_retries - 1:
                    wait = 2 ** (attempt + 1)
                    print(f"    Retry {attempt + 1}/{max_retries} in {wait}s: {e}")
                    time.sleep(wait)
                else:
                    raise
