import copy
import time
import json
import dataclasses
import pickle
import threading
import types

import pytest
import numpy as np

from juturna.components import Message
from juturna.components import _message

from juturna.payloads._payloads import AudioPayload
from juturna.payloads._payloads import ImagePayload
from juturna.payloads._payloads import VideoPayload
from juturna.payloads._payloads import BytesPayload
from juturna.payloads._payloads import Batch
from juturna.payloads._payloads import ObjectPayload
from juturna.payloads._payloads import BasePayload
from juturna.payloads._draft import Draft


def test_message_init():
    msg = Message()

    assert msg.created_at is not None
    assert msg.creator is None
    assert msg.version == -1
    assert msg.payload is None
    assert msg.id == 0
    assert msg.meta == dict()
    assert msg.timers == dict()
    assert msg._data_source_id == None


def test_message_init_with_params():
    msg = Message(creator='test_creator', version=1, payload='test_payload')

    assert msg.created_at is not None
    assert msg.creator == 'test_creator'
    assert msg.version == 1
    assert msg.payload == 'test_payload'
    assert msg.meta == dict()
    assert msg.timers == dict()


def test_message_init_with_meta():
    msg = Message()

    msg.meta = {'key': 'value'}
    msg.meta['other_key'] = 'other_value'

    assert msg.meta == {'key': 'value', 'other_key': 'other_value'}


def test_message_init_with_timers():
    msg = Message()

    msg.timer('timer1', 1.0)
    msg.timer('timer2', 2.0)

    assert msg.timers == {'timer1': 1.0, 'timer2': 2.0}


def test_message_with_timer_copy():
    msg = Message()

    msg.timer('timer1', 1.0)
    msg.timer('timer2', 2.0)

    other_msg = Message(timers_from=msg)

    msg.timer('timer2', 3.0)
    other_msg.timer('timer3', 3.0)

    assert other_msg.timers['timer1'] == 1.0
    assert other_msg.timers['timer2'] == 2.0
    assert other_msg.timers['timer3'] == 3.0


def test_message_init_with_payload():
    msg = Message()

    msg.payload = {'key': 'value'}

    assert msg.payload == {'key': 'value'}


@pytest.fixture
def clock(monkeypatch):
    """Readings of the clock timeit() uses, consumed one per call"""
    readings = list()
    fake_time = types.SimpleNamespace(
        time=time.time, perf_counter=lambda: readings.pop(0)
    )

    monkeypatch.setattr(_message, 'time', fake_time)

    return readings


def test_message_timer_context(clock):
    msg = Message()
    clock.extend([10.0, 10.5])

    with msg.timeit('test_timer'):
        pass

    assert 'test_timer' in msg.timers
    assert msg.timers['test_timer'] > 0


def test_message_timer_duration(clock):
    msg = Message()
    clock.extend([100.0, 102.0])

    with msg.timeit('test_timer'):
        pass

    np.testing.assert_approx_equal(
        msg.timers['test_timer'], 2.0, significant=5
    )


def test_message_duration_timer_reset(clock):
    msg = Message()
    clock.extend([100.0, 101.0, 200.0, 202.0])

    with msg.timeit('test_timer_1'):
        pass

    with msg.timeit('test_timer_2'):
        pass

    np.testing.assert_approx_equal(
        msg.timers['test_timer_1'], 1.0, significant=5
    )

    np.testing.assert_approx_equal(
        msg.timers['test_timer_2'], 2.0, significant=5
    )


def test_message_repr_string():
    msg = Message()

    assert str(msg) == '<Message from None, v. -1>'


def test_message_repr_dict():
    msg = Message()

    assert msg.to_dict() == {
        'created_at': msg.created_at,
        'creator': None,
        'version': -1,
        'id': 0,
        'payload': None,
        'meta': {},
        'timers': {},
    }


def test_message_to_json():
    msg = Message()

    json_str = msg.to_json()

    assert isinstance(json_str, str)
    assert 'created_at' in json_str
    assert 'creator' in json_str
    assert 'version' in json_str
    assert 'id' in json_str
    assert 'payload' in json_str
    assert 'meta' in json_str
    assert 'timers' in json_str


def test_message_to_json_custom_encoder():
    msg = Message()
    msg.payload = AudioPayload(audio=np.ndarray(10))

    json_str = msg.to_json(encoder=lambda x: 'custom_serialised')

    assert isinstance(json_str, str)
    assert 'created_at' in json_str
    assert 'creator' in json_str
    assert 'version' in json_str
    assert 'id' in json_str
    assert 'payload' in json_str
    assert 'meta' in json_str
    assert 'timers' in json_str

    recoded = json.loads(json_str)

    assert 'created_at' in recoded.keys()
    assert 'creator' in recoded.keys()
    assert 'version' in recoded.keys()
    assert 'id' in recoded.keys()
    assert 'payload' in recoded.keys()
    assert 'meta' in recoded.keys()
    assert 'timers' in recoded.keys()

    assert recoded['payload'] == 'custom_serialised'

def test_message_serialisation_audio():
    test_payload = AudioPayload(
        audio=np.asarray([1, 2, 3, 4, 5, 6, 7, 8, 9, 0]),
        sampling_rate=10,
        channels=2,
        audio_format='int32',
        start=0,
        end=5
    )

    test_message = Message(creator='tester', version=7, payload=test_payload)

    serialised = test_message.to_json()
    decoded = json.loads(serialised)

    assert isinstance(decoded['payload'], dict)
    assert isinstance(decoded['payload']['audio'], list)
    assert len(decoded['payload']['audio']) == 10
    assert decoded['payload']['audio'] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 0]
    assert decoded['payload']['sampling_rate'] == 10
    assert decoded['payload']['channels'] == 2
    assert decoded['payload']['audio_format'] == 'int32'
    assert decoded['payload']['start'] == 0
    assert decoded['payload']['end'] == 5


def test_message_serialisation_image():
    test_payload = ImagePayload(
        image=np.ndarray((10, 10, 3)),
        width=10,
        height=10,
        depth=3,
        pixel_format='test_format',
        timestamp=111.11
    )

    test_message = Message(creator='tester', version=7, payload=test_payload)

    serialised = test_message.to_json()
    decoded = json.loads(serialised)

    assert isinstance(decoded['payload'], dict)
    assert isinstance(decoded['payload']['image'], list)
    assert len(decoded['payload']['image']) == 10
    assert decoded['payload']['width'] == 10
    assert decoded['payload']['height'] == 10
    assert decoded['payload']['depth'] == 3
    assert decoded['payload']['pixel_format'] == 'test_format'
    assert decoded['payload']['timestamp'] == 111.11


def test_message_freeze_modify_message():
    test_message = Message(creator='tester', version=10)

    test_message._freeze()

    with pytest.raises(TypeError) as context:
        test_message.creator = 'new_tester'

    assert 'frozen messages cannot be modified' in str(context.value)
    assert test_message.creator == 'tester'


def test_message_freeze_delete_message_attr():
    test_message = Message(creator='tester', version=10)

    test_message._freeze()

    with pytest.raises(TypeError) as context:
        del test_message.creator

    assert 'frozen messages cannot be modified' in str(context.value)
    assert test_message.creator == 'tester'


def test_message_freeze_meta():
    test_message = Message(creator='tester', version=10)

    test_message.meta['first_value'] = 10

    test_message._freeze()

    with pytest.raises(TypeError) as context:
        test_message.meta['first_value'] = 20

    assert "'mappingproxy' object does not support item assignment" in str(context.value)
    assert test_message.meta['first_value'] == 10


def test_message_freeze_timers():
    test_message = Message(creator='tester', version=10)

    test_message._freeze()

    with pytest.raises(TypeError) as context:
        with test_message.timeit('not_allowed'):
            pass

    assert 'frozen messages cannot be modified' in str(context.value)
    assert len(test_message.timers.keys()) == 0


def test_message_draft_payload():
    test_message = Message(
        creator='tester',
        version=7,
        payload=Draft(AudioPayload)
    )

    test_message.payload.sampling_rate = 1001
    test_message.payload.channels = 12

    test_message._freeze()

    assert isinstance(test_message.payload, AudioPayload)
    assert test_message.payload.sampling_rate == 1001
    assert test_message.payload.channels == 12


def test_message_draft_payload_object():
    test_message = Message(
        creator='tester',
        version=7,
        payload=Draft(ObjectPayload)
    )

    test_message.payload.first_key = 10
    test_message.payload.second_key = 'value'
    test_message.payload.third_key = False

    test_message._freeze()

    assert isinstance(test_message.payload, ObjectPayload)
    assert test_message.payload['first_key'] == 10
    assert test_message.payload['second_key'] == 'value'
    assert test_message.payload['third_key'] == False


def test_message_draft_payload_object_attr():
    test_message = Message(
        creator='tester',
        version=7,
        payload=Draft(ObjectPayload)
    )

    test_message.payload['first_key'] = 10
    test_message.payload['second_key'] = 'value'
    test_message.payload['third_key'] = False

    test_message._freeze()

    assert isinstance(test_message.payload, ObjectPayload)
    assert test_message.payload['first_key'] == 10
    assert test_message.payload['second_key'] == 'value'
    assert test_message.payload['third_key'] == False


def test_message_immutable_payload():
    test_payload = AudioPayload(
        audio=np.ndarray(10),
        sampling_rate=10,
        channels=2,
        start=0,
        end=5
    )

    test_message = Message(creator='tester', version=7, payload=test_payload)

    with pytest.raises(dataclasses.FrozenInstanceError) as context:
        test_message.payload.channels = 1

    assert "cannot assign to field 'channels'" in str(context.value)
    assert test_message.payload.channels == 2


def _frozen(payload=None, **meta):
    message = Message(creator='tester', payload=payload)
    message.meta.update(meta)
    message._freeze()

    return message


@dataclasses.dataclass(frozen=True)
class _Detections(BasePayload):
    mask: np.ndarray = dataclasses.field(default_factory=lambda: np.zeros(4))
    crops: tuple = ()
    boxes: list = dataclasses.field(default_factory=list)
    frame: ImagePayload = dataclasses.field(default_factory=ImagePayload)


def test_freeze_makes_payload_arrays_read_only():
    audio = np.zeros(4)
    message = _frozen(AudioPayload(audio=audio))

    with pytest.raises(ValueError, match='read-only'):
        message.payload.audio[0] = 99

    # the sender's own reference is the same array
    with pytest.raises(ValueError, match='read-only'):
        audio[0] = 99

    assert message.payload.audio.tolist() == [0, 0, 0, 0]


def test_freeze_reaches_nested_payloads_and_sequence_fields():
    payload = _Detections(
        crops=(ImagePayload(image=np.zeros((2, 2))),),
        boxes=[np.zeros(4)],
        frame=ImagePayload(image=np.zeros((2, 2))),
    )

    _frozen(payload)

    for array in (
        payload.mask,
        payload.crops[0].image,
        payload.boxes[0],
        payload.frame.image,
    ):
        assert not array.flags.writeable


def test_freeze_makes_object_payload_arrays_read_only():
    payload = ObjectPayload(mask=np.zeros(4), label='cat')

    _frozen(payload)

    assert not payload.mask.flags.writeable


def test_clone_of_a_frozen_payload_is_writable():
    message = _frozen(AudioPayload(audio=np.zeros(4)))

    copy = message.payload.clone()
    copy.audio[0] = 1

    assert copy.audio[0] == 1
    assert message.payload.audio[0] == 0


def test_freeze_makes_nested_meta_read_only():
    message = _frozen(tags=['x'], vad={'start': 0.1}, ids={1, 2})

    with pytest.raises(AttributeError):
        message.meta['tags'].append('y')

    with pytest.raises(TypeError, match='frozen message meta'):
        message.meta['vad']['start'] = 0.5

    with pytest.raises(TypeError, match='frozen message meta'):
        message.meta['vad'].update(end=1.0)

    assert message.meta['tags'] == ('x',)
    assert message.meta['vad'] == {'start': 0.1}
    assert message.meta['ids'] == frozenset({1, 2})


def test_sender_changes_after_freeze_do_not_reach_the_message():
    message = Message(creator='tester')
    tags = ['x']
    message.meta['tags'] = tags
    meta = message.meta
    timers = message.timers

    message._freeze()

    tags.append('y')
    meta['late'] = True
    timers['late'] = 1.0

    assert message.meta == {'tags': ('x',)}
    assert dict(message.timers) == {}


def test_frozen_meta_stays_serialisable():
    message = _frozen(tags=['x'], vad={'start': 0.1})

    assert json.loads(message.to_json())['meta'] == {
        'tags': ['x'],
        'vad': {'start': 0.1},
    }
    assert pickle.loads(pickle.dumps(dict(message.meta))) == {
        'tags': ('x',),
        'vad': {'start': 0.1},
    }


def test_timer_keeps_a_zero_value():
    message = Message()

    message.timer('t', 0.0)

    assert message.timers['t'] == 0.0


def test_timeit_ignores_wall_clock_jumps(monkeypatch):
    message = Message()
    wall_clock = iter([100.0, 1100.0])
    monkeypatch.setattr(time, 'time', lambda: next(wall_clock, 1100.0))

    with message.timeit('t'):
        pass

    assert message.timers['t'] < 1.0


def test_message_ids_are_unique_across_threads():
    ids = list()
    lock = threading.Lock()

    def create():
        local = [Message().id for _ in range(5_000)]

        with lock:
            ids.extend(local)

    threads = [threading.Thread(target=create) for _ in range(8)]

    for thread in threads:
        thread.start()

    for thread in threads:
        thread.join()

    assert len(set(ids)) == len(ids) == 40_000


# -- frozen messages can be copied and pickled -------------------------------


def _received_message() -> Message:
    message = Message(
        creator='source',
        version=3,
        payload=AudioPayload(audio=np.arange(4, dtype=np.int16)),
    )
    message.meta['tags'] = ['a', 'b']
    message.meta['nested'] = {'levels': [1, 2], 'mask': np.ones(2)}
    message.timer('produced', 1.5)
    message._data_source_id = 9
    message._freeze()

    return message


@pytest.mark.parametrize(
    'duplicate',
    [
        lambda m: pickle.loads(pickle.dumps(m)),
        lambda m: pickle.loads(pickle.dumps(m, protocol=2)),
        copy.deepcopy,
        copy.copy,
    ],
    ids=['pickle', 'pickle-2', 'deepcopy', 'copy'],
)
def test_a_frozen_message_can_be_duplicated(duplicate):
    message = _received_message()
    back = duplicate(message)

    assert back is not message
    assert (back.id, back.created_at) == (message.id, message.created_at)
    assert (back.creator, back.version) == ('source', 3)
    assert back._data_source_id == 9
    assert dict(back.timers) == {'produced': 1.5}
    assert back.meta['tags'] == ('a', 'b')
    assert back.meta['nested']['levels'] == (1, 2)
    assert np.array_equal(back.payload.audio, message.payload.audio)

    # still frozen, in depth
    assert back._is_frozen

    with pytest.raises(TypeError):
        back.version = 4

    with pytest.raises(TypeError):
        back.meta['other'] = 1

    with pytest.raises(TypeError):
        back.meta['nested']['levels'] = ()

    with pytest.raises(TypeError):
        back.timers['other'] = 1

    with pytest.raises(ValueError):
        back.payload.audio[0] = 7

    with pytest.raises(ValueError):
        back.meta['nested']['mask'][0] = 7


def test_a_message_that_is_not_frozen_stays_so_when_duplicated():
    message = Message(creator='source', version=3)
    message.meta['tags'] = ['a']

    back = pickle.loads(pickle.dumps(message))
    back.meta['tags'].append('b')
    back.version = 4

    assert not back._is_frozen
    assert back.id == message.id
    assert back.meta == {'tags': ['a', 'b']}
    assert message.meta == {'tags': ['a']}


def test_copy_gives_a_message_that_can_be_changed():
    message = _received_message()
    copied = message.copy()

    assert not copied._is_frozen
    assert copied.id != message.id
    assert (copied.creator, copied.version) == ('source', 3)
    assert copied.payload is message.payload
    assert copied._data_source_id is None

    copied.version = 4
    copied.meta['other'] = 1
    copied.meta['nested']['levels'] = [3]
    copied.timer('copied', 2.5)
    copied.payload = BytesPayload(cnt=b'x')

    # the received message is untouched
    assert message.version == 3
    assert dict(message.timers) == {'produced': 1.5}
    assert sorted(message.meta) == ['nested', 'tags']
    assert message.meta['nested']['levels'] == (1, 2)
    assert isinstance(message.payload, AudioPayload)

    assert dict(copied.timers) == {'produced': 1.5, 'copied': 2.5}


def test_copy_takes_a_new_creator():
    message = _received_message()

    assert message.copy(creator='relay').creator == 'relay'
    assert Message(creator='a').copy().creator == 'a'


def test_copy_of_a_message_that_is_not_frozen_is_independent():
    message = Message(creator='source')
    message.meta['nested'] = {'levels': [1]}

    copied = message.copy()
    copied.meta['nested']['other'] = 1

    assert message.meta == {'nested': {'levels': [1]}}


# -- a batch is frozen with the message that carries it ----------------------


def test_freezing_a_batch_freezes_its_messages():
    inner = Message(
        creator='source', payload=AudioPayload(audio=np.zeros(2))
    )
    inner.meta['tags'] = ['a']
    outer = Message(creator='aggregator', payload=Batch(messages=[inner]))

    outer._freeze()

    assert inner._is_frozen
    assert type(outer.payload.messages) is tuple

    with pytest.raises(TypeError):
        inner.version = 4

    with pytest.raises(TypeError):
        inner.meta['other'] = 1

    with pytest.raises(ValueError):
        inner.payload.audio[0] = 1


def test_a_batch_of_received_messages_can_be_pickled():
    outer = Message(
        creator='aggregator',
        payload=Batch(messages=(_received_message(), _received_message())),
    )
    outer._freeze()

    # the browser transport pickles the payloads it has no layout for
    payload = pickle.loads(pickle.dumps(outer.payload))

    assert [m.version for m in payload.messages] == [3, 3]
    assert all(m._is_frozen for m in payload.messages)
    assert payload.size_bytes == outer.payload.size_bytes == 16

    cloned = outer.payload.clone()

    assert [m.id for m in cloned.messages] == [
        m.id for m in outer.payload.messages
    ]
