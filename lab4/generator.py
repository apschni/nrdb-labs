import json
import random
import time
from urllib.error import URLError
from urllib.request import Request, urlopen


PHASES = (
    ("normal", 100, (6, 2, 2), 0.07),
    ("promotion", 300, (3, 5, 2), 0.07),
    ("payment_problem", 300, (3, 5, 2), 0.35),
    ("recovery", 100, (6, 2, 2), 0.07),
)


def make_order(channel_weights, ads_cancellations):
    channel = random.choices(("Organic", "Ads", "Email"), weights=channel_weights)[0]
    return {
        "category": random.choices(("Stationery", "Books", "Home", "Electronics"), weights=(4, 3, 2, 1))[0],
        "channel": channel,
        "quantity": random.choices((1, 2, 3), weights=(7, 2, 1))[0],
        "payment_success": random.random() >= (ads_cancellations if channel == "Ads" else 0.07),
    }


def main():
    started = time.monotonic()
    while True:
        name, size, weights, cancellations = PHASES[int((time.monotonic() - started) // 60) % len(PHASES)]
        orders = [make_order(weights, cancellations) for _ in range(size)]
        request = Request(
            "http://app:8000/orders",
            data=json.dumps(orders).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=15) as response:
                result = json.load(response)
            print(f"{result['created_at']} phase={name} inserted={result['inserted']}", flush=True)
        except (URLError, TimeoutError) as error:
            print(f"phase={name} failed={error}", flush=True)
        time.sleep(5)


if __name__ == "__main__":
    main()
