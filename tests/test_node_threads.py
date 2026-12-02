import time
import threading
import juturna as jt
from juturna.components import Message, Node, State
from juturna.payloads import BytesPayload

class SlowNode(Node):
    def update(self, message: Message, **kwargs):
        time.sleep(0.01)

class GatedSlowNode(Node):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.gate = threading.Event()

    def update(self, message: Message, **kwargs):
        self.gate.wait(timeout=10)


def test_worker_queue_saturation_no_deadlock(monkeypatch, wait_for_condition):
    monkeypatch.setattr(jt.meta, 'JUTURNA_MAX_QUEUE_SIZE', 10)

    node = GatedSlowNode(node_name="stress_node", pipe_name="test_pipe")
    node.start()

    # 20 times the queue size, consumed slower than they are produced
    num_messages = 200
    real_data = b"data" * 256
    payload = BytesPayload(cnt=real_data)

    def produce():
        for i in range(num_messages):
            msg = Message(payload=payload, creator="test_source", version=i)
            node.put(msg)

    producer = threading.Thread(target=produce, daemon=True)

    try:
        producer.start()

        # the first message is held in update(), the queue fills up
        assert wait_for_condition(node._queue.full, timeout=5), (
            "the input queue never saturated"
        )
        assert producer.is_alive(), "put() did not wait on a full queue"

        node.gate.set()
        producer.join(timeout=10)

        assert not producer.is_alive(), "Deadlock detected: put() never returned"

        success = wait_for_condition(
            lambda: node._last_data_source_evt_id == num_messages - 1,
            timeout=10
        )

        assert success, f"Deadlock detected: threads did not process all messages in time, last processed ID: {node._last_data_source_evt_id}"

    finally:
        node.gate.set()
        node.stop()

def test_stop_draining_no_deadlock_with_real_work(wait_for_condition):
    node = SlowNode(node_name="draining_node", pipe_name="test_pipe")
    node.start()

    payload = BytesPayload(cnt=b"important_data")

    for i in range(30):
        msg = Message(payload=payload, creator="test_source", version=i)
        node.put(msg)

    def stop_node():
        node.stop()

    stop_thread = threading.Thread(target=stop_node)
    stop_thread.start()

    stop_thread.join(timeout=5) # Wait up to 5 seconds for the thread to finish

    assert not stop_thread.is_alive(), "Deadlock detected in node.stop()"
    assert node._last_data_source_evt_id == 29, f"Not all messages were processed during draining, last processed ID: {node._last_data_source_evt_id}"


class BlockingNode(Node):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.release = threading.Event()
        self.calls = 0

    def update(self, message: Message, **kwargs):
        self.calls += 1
        self.release.wait()


def test_kill_returns_while_update_is_blocked(monkeypatch, wait_for_condition):
    monkeypatch.setattr(jt.meta, 'JUTURNA_THREAD_JOIN_TIMEOUT', 0.2)

    node = BlockingNode(node_name="blocked_node", pipe_name="test_pipe")
    node.start()
    worker = node._worker_thread

    for i in range(3):
        node.put(Message(creator="test_source", version=i))

    assert wait_for_condition(lambda: node.calls == 1, timeout=5)

    kill_thread = threading.Thread(target=node.kill)
    kill_thread.start()
    kill_thread.join(timeout=5)

    try:
        assert not kill_thread.is_alive(), "kill() blocked on a busy update()"
        assert node.health['stuck_workers'] == ['_worker_blocked_node']
    finally:
        node.release.set()

    # once update() returns, the thread exits without processing the rest
    assert wait_for_condition(lambda: not worker.is_alive(), timeout=5)
    assert node.calls == 1


def test_stop_waits_for_blocked_update(wait_for_condition):
    node = BlockingNode(node_name="waiting_node", pipe_name="test_pipe")
    node.start()
    node.put(Message(creator="test_source", version=0))

    assert wait_for_condition(lambda: node.calls == 1, timeout=5)

    stop_thread = threading.Thread(target=node.stop)
    stop_thread.start()
    stop_thread.join(timeout=0.5)

    assert stop_thread.is_alive(), "stop() must wait for update() to return"

    node.release.set()
    stop_thread.join(timeout=5)

    assert not stop_thread.is_alive()
    assert node.health['stuck_workers'] == []
