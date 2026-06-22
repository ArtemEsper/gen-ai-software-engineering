from pathlib import Path

from fastmcp import FastMCP

mcp = FastMCP("Lorem Ipsum Server")

_LOREM_FILE = Path(__file__).parent / "lorem-ipsum.md"


def _get_words(word_count: int) -> str:
    """Return the first word_count words from lorem-ipsum.md.

    Raises ValueError for non-positive or out-of-range values so both
    the resource and the tool surface the same error messages.
    """
    if not isinstance(word_count, int) or isinstance(word_count, bool):
        raise ValueError(f"word_count must be an integer, got {type(word_count).__name__!r}")
    if word_count < 1:
        raise ValueError(f"word_count must be >= 1, got {word_count}")

    text = _LOREM_FILE.read_text(encoding="utf-8")
    words = text.split()

    if word_count > len(words):
        raise ValueError(
            f"word_count {word_count} exceeds available words ({len(words)}). "
            f"Choose a value between 1 and {len(words)}."
        )

    return " ".join(words[:word_count])


@mcp.resource("lorem-ipsum://content")
def lorem_content_default() -> str:
    """Resource URI: lorem-ipsum://content

    Returns the default 30 words from lorem-ipsum.md.
    """
    return _get_words(30)


@mcp.resource("lorem-ipsum://content/{word_count}")
def lorem_content(word_count: int) -> str:
    """Resource URI: lorem-ipsum://content/{word_count}

    Returns word_count words from lorem-ipsum.md.
    Example: lorem-ipsum://content/10
    """
    return _get_words(word_count)


@mcp.tool()
def read(word_count: int = 30) -> str:
    """Read word_count words from lorem-ipsum.md.

    Args:
        word_count: Number of words to return. Must be between 1 and the
                    total word count of lorem-ipsum.md. Defaults to 30.

    Returns:
        A space-separated string of the first word_count words.
    """
    return _get_words(word_count)


if __name__ == "__main__":
    mcp.run()
