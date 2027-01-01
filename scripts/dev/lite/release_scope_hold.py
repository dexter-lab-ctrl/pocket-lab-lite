"""Fail-closed release hold while protected publisher authority is deferred."""

REASON = "protected_publisher_authority_deferred_to_workstream_3"


def main() -> None:
    raise SystemExit(REASON)


if __name__ == "__main__":
    main()
