import json
import shutil
import pathlib

import pytest

import numpy as np

import juturna as jt

from juturna.names import PipelineStatus


def test_simple_pipe_generated_messages(test_config, wait_for_condition):
    p = test_config['test_pipeline_folder']

    pipeline_config = {
        'version': '0.2.0',
        "pipeline": {
            'name': 'e2e_test_pipeline_generated_messages',
            'id': 'e2e_1',
            'folder': f'{p}/e2e_test_pipeline',
            'nodes': [
                {
                    'name': 'source_1',
                    'type': 'contrib.jt_test.nodes.Sequencer',
                    'configuration': {'rate': 20}
                },
                {
                    'name': 'sink_1',
                    'type': 'contrib.jt_test.nodes.Crasher',
                    'configuration': {}
                }
            ],
            'links': [{'from': 'source_1', 'to': 'sink_1'}]
        }
    }

    pipeline = jt.components.Pipeline(pipeline_config)
    pipeline.warmup()

    pipeline.start()
    sink = pipeline._nodes['sink_1']

    assert wait_for_condition(lambda: len(sink.messages) >= 4, timeout=5), (
        f'Expected 4 messages, got {len(sink.messages)}'
    )

    pipeline.stop()

    # counted after stop(): the source sends until it is stopped
    sent = pipeline._nodes['source_1']._transmitted

    assert len(sink.messages) == sent, (
        f'Sent {sent} messages, received {len(sink.messages)}'
    )

    for message in pipeline._nodes['sink_1'].messages:
        assert isinstance(message, jt.components.Message)
        assert isinstance(message.payload, jt.payloads.AudioPayload)


def test_simple_pipe_dumped_messages(test_config, wait_for_condition):
    p = test_config['test_pipeline_folder']

    pipeline_config = {
        'version': '0.2.0',
        "pipeline": {
            'name': 'e2e_test_pipeline_dumped_messages',
            'id': 'e2e_1',
            'folder': f'{p}/e2e_test_pipeline',
            'nodes': [
                {
                    'name': 'source_1',
                    'type': 'contrib.jt_test.nodes.Sequencer',
                    'configuration': {'rate': 20}
                },
                {
                    'name': 'sink_1',
                    'type': 'contrib.jt_test.nodes.Crasher',
                    'configuration': {}
                }
            ],
            'links': [{'from': 'source_1', 'to': 'sink_1'}]
        }
    }

    pipeline = jt.components.Pipeline(pipeline_config)
    pipeline.warmup()

    pipeline.start()

    assert wait_for_condition(
        lambda: len(pipeline._nodes['sink_1'].messages) >= 4, timeout=5
    ), 'Expected 4 messages'

    pipeline.stop()

    for idx in range(4):
        with open(f'{p}/e2e_test_pipeline/source_1/message_{idx}.json') as f:
            message = json.load(f)

        assert 'creator' in message.keys()
        assert 'version' in message.keys()
        assert 'payload' in message.keys()

        assert 'audio' in message['payload'].keys()
        assert message['payload']['sampling_rate'] == 16_000
        assert message['payload']['channels'] == 1
        assert message['payload']['audio_format'] == 'int16'

        audio = np.asarray(message['payload']['audio'])

        assert audio.shape == (32_000, 1)


def test_simple_pipe_aggregates_in_state(test_config, wait_for_condition):
    p = test_config['test_pipeline_folder']

    pipeline_config = {
        'version': '0.2.0',
        "pipeline": {
            'name': 'e2e_test_pipeline_synchroniser',
            'id': 'e2e_1',
            'folder': f'{p}/e2e_test_pipeline_sync',
            'nodes': [
                {
                    'name': 'source_1',
                    'type': 'contrib.jt_test.nodes.Sequencer',
                    'configuration': {
                        'sample_rate': 100,
                        'rate': 20
                    }
                },
                {
                    'name': 'proc_1',
                    'type': 'contrib.jt_test.nodes.Aggregator',
                    'configuration': {}
                }
            ],
            'links': [{'from': 'source_1', 'to': 'proc_1'}]
        }
    }

    pipeline = jt.components.Pipeline(pipeline_config)
    pipeline.warmup()

    pipeline.start()

    assert wait_for_condition(
        lambda: pipeline._nodes['proc_1']._received >= 1, timeout=5
    ), 'Expected a batch of 3 messages'

    pipeline.stop()

    with open(f'{p}/e2e_test_pipeline_sync/proc_1/batch_0.json') as f:
        dump = json.load(f)

    assert len(dump['payload']) == 3
