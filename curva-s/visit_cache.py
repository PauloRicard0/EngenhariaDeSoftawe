"""Cache limitado a visitas de planejamento imutável; jamais armazena dados de sessão."""
from threading import Lock

class VisitCache:
    def __init__(self):
        self.lock=Lock(); self.key=None; self.value=None
    def get(self,key,build):
        with self.lock:
            if self.key!=key:
                value=build()
                self.key=key; self.value=value
            # Reservation is frozen and its fields are immutable. Isolate the mutable containers.
            return {box:list(visits) for box,visits in self.value.items()}
