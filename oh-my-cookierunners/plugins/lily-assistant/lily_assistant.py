"""lily-assistant plugin — PureLily-focused assistant commands.

Provides helpers that keep White Lily Cookie + Pure Vanilla Cookie at the
heart of the Everbloom Kingdom without crowding out other Cookies.
"""


def purelily_summary() -> str:
    return (
        "PureLily = White Lily Cookie + Pure Vanilla Cookie.\n"
        "Both are equally important parts of PureLily.\n"
        "OG White Lily (original appearance/chapter) is honored and retired.\n"
        "Pure Vanilla Cookie is never erased from PureLily."
    )


def greet() -> str:
    return "🌸🍪 Hello from PureLily's Everbloom assistant!"


if __name__ == "__main__":
    print(greet())
    print()
    print(purelily_summary())
