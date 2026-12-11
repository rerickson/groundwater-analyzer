"""Run Session steps off the UI thread. Only core computation happens here;
figures are built on the main thread when a step finishes."""
from __future__ import annotations
import traceback

from PySide6.QtCore import QObject, QRunnable, Signal, Slot


class WorkerSignals(QObject):
    progress = Signal(int, int)
    finished = Signal(str, object)    # step name, result
    failed = Signal(str, str)         # step name, message


class StepWorker(QRunnable):
    def __init__(self, step: str, fn, *args, **kwargs):
        super().__init__()
        self.step, self.fn, self.args, self.kwargs = step, fn, args, kwargs
        self.signals = WorkerSignals()

    @Slot()
    def run(self):
        try:
            if "progress" in self.fn.__code__.co_varnames:
                self.kwargs.setdefault("progress", lambda i, n: self.signals.progress.emit(i, n))
            res = self.fn(*self.args, **self.kwargs)
            self.signals.finished.emit(self.step, res)
        except Exception as e:  # surfaced to the user, full trace in log
            self.signals.failed.emit(self.step, f"{e}\n\n{traceback.format_exc()}")
