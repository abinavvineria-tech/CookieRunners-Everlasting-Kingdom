"""cookie-run-tools plugin — Cookie Run kingdom & event tooling."""


def kingdoms() -> list[str]:
    return [
        "Everbloom Kingdom",
        "Pure Vanilla Kingdom",
        "Dark Cacao Kingdom",
        "Strawberry Kingdom",
    ]


def event_status() -> str:
    return "No active Cookie Run: Kingdom event (checked via local data only)."


if __name__ == "__main__":
    print("Cookie Run Kingdoms:")
    for k in kingdoms():
        print(f"  - {k}")
    print()
    print(event_status())
