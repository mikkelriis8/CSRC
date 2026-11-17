
def is_newer_state(incoming, current):
    """Check whether an incoming state is newer than the stored state."""

    # No previous state exists.
    if current is None:
        return True

    # Sequence numbers must belong to the same source.
    if incoming["SourceId"] != current["SourceId"]:
        raise ValueError(
            "Cannot compare sequences from different sources"
        )

    # Only a strictly newer sequence may replace the state.
    return incoming["Sequence"] > current["Sequence"]
