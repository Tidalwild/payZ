"""Stub world. Later: one function that talks to a real pay API. Not here."""


class StubWorld:
    def __init__(self, mode: str = "ack"):
        # ack | drop | refuse
        self.mode = mode

    def apply(self, to: str, cents: int, attempt_id: int):
        if self.mode == "ack":
            return True
        if self.mode == "refuse":
            return False
        return None  # drop ACK → Uncertain
