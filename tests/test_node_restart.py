"""Regression tests for restarting a node after a timed-out shutdown."""

import threading

import pytest

import juturna as jt
from juturna.components import Message, Node


@pytest.mark.parametrize('blocked', ['source', 'worker'])
def test_restart_does_not_revive_killed_thread(monkeypatch, blocked):
    """A delayed source or update must not rejoin the new run."""
    monkeypatch.setattr(jt.meta, 'JUTURNA_THREAD_JOIN_TIMEOUT', 0.05)
    entered = threading.Event()
    release = threading.Event()
    processed = []
    first_source = True
    source_lock = threading.Lock()

    class Restartable(Node):
        def update(self, message: Message, **kwargs):
            if message.creator == 'blocked-update':
                entered.set()
                release.wait(timeout=5)
            processed.append(message.creator)

    def source():
        nonlocal first_source
        with source_lock:
            first = first_source
            first_source = False
        if first:
            entered.set()
            release.wait(timeout=5)
            return Message(creator='stale-source', version=0)
        return None

    node = Restartable(node_name='restart', pipe_name='test_pipe')
    if blocked == 'source':
        node.set_source(source, by=0.01)

    node.start()
    old = node._source_thread if blocked == 'source' else node._worker_thread
    try:
        if blocked == 'worker':
            node.put(Message(creator='blocked-update', version=0))
        assert entered.wait(timeout=2)
        node.kill()
        assert old.is_alive()
        assert old.name in node.health['stuck_workers']
        node.start()
        node.put(Message(creator='new-message', version=1))
        release.set()
        old.join(timeout=1)
        assert not old.is_alive(), 'the killed thread resumed after restart'
        node.stop()
        assert 'new-message' in processed
        assert 'stale-source' not in processed
    finally:
        release.set()
        node.kill()
        old.join(timeout=1)
