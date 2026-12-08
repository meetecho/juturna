.. _releases_support:

Juturna in production
=====================

What to know before you run Juturna in production: who maintains it, how
releases are versioned, how long each release line gets fixes, where your
data goes, and the limits still open.

Who maintains Juturna
---------------------

Juturna is written and maintained by
`Meetecho <https://www.meetecho.com/en/?utm_source=juturna-docs&utm_medium=docs&utm_campaign=juturna3>`_,
the team behind the Janus® WebRTC server and a 2009 spin-off of the
University of Napoli Federico II. It is open source under the
`MIT license <https://github.com/meetecho/juturna/blob/main/LICENSE>`_.

Releases are cut with release-please from the Conventional Commits on
``main``, and each one comes with a
`changelog <https://github.com/meetecho/juturna/blob/main/CHANGELOG.md>`_.

Versions
--------

Juturna follows `semantic versioning <https://semver.org>`_:

- a **patch** release (3.0.x) fixes bugs and security issues, and changes no
  behaviour you rely on;
- a **minor** release (3.x) adds features. A configuration key, CLI option or
  public class that goes away is first **deprecated**: it keeps working and
  logs a warning for at least one minor release and at least six months,
  whichever is longer, before it is removed;
- a **major** release (4.0) may break compatibility, and comes with a
  migration guide, as :doc:`../how_to/migrate_from_2` did for 3.0.

The public API is what these pages document: the pipeline configuration, the
CLI, the HTTP API of ``juturna serve`` and the node contract (``Node``,
``update()``, ``transmit()``, messages and payloads), plus the message format
between a web page and the browser nodes. Modules whose names start with an
underscore are internal, even where the node pages name them to generate the
reference.

``juturna-nodes`` is versioned on its own and is still at 0.x: a minor
release (0.3) may change node arguments, and its changelog says how. The
package declares the Juturna version it needs, and the version menu of these
pages shows the node catalogue of each ``juturna-nodes`` release.

Supported release lines
-----------------------

Juturna 3.0.0 was released on 12 November 2026.

.. list-table::
   :header-rows: 1

   * - Line
     - Bug fixes
     - Security fixes
   * - 3.x (current)
     - on the latest 3.x minor
     - on the latest 3.x minor
   * - 2.x
     - no
     - until 12 May 2027

Fixes are released as patch releases of the latest minor: to get them,
upgrade to it. With Meetecho support, fixes are also provided on every 3.x
minor for 18 months from its release, and beyond 18 months by contract.

How to report a vulnerability, and how it is handled, is in
`SECURITY.md <https://github.com/meetecho/juturna/blob/main/SECURITY.md>`_.

Getting help
------------

- **Community**: bugs and feature requests go to the
  `issues <https://github.com/meetecho/juturna/issues>`_ of the repository
  they concern (``juturna``, ``juturna_nodes``, ``juturna-browser``), and
  questions to the
  `discussions <https://github.com/meetecho/juturna/discussions>`_. The
  maintainers answer there, with no guaranteed response time.
- **Meetecho support**: help with pipelines in production, fixes on older
  3.x minors, custom nodes and integrations, tuning and scaling are services
  of the team that maintains Juturna. See :doc:`../work_with_meetecho`.

.. _releases_support_data:

Where your data goes
--------------------

Juturna runs on your own machines, and the models of the official nodes run
locally. The core sends nothing out: there is no usage reporting, and the
telemetry managers keep their records local (``csv`` writes a file in the
pipeline folder, ``memory`` keeps them in the process, ``browser`` posts them
to the page that runs the pipeline). ``juturna serve`` and ``juturna
remotize`` only listen for requests.

Your audio, video and results leave the machine only through nodes you
configure to send them. In ``juturna-nodes``, these are:

.. list-table::
   :header-rows: 1

   * - Node
     - Sends
     - To (default)
   * - ``NotifierHTTP``
     - each message, as an HTTP POST
     - ``endpoint`` (``http://localhost:8080``)
   * - ``NotifierUDP``
     - each message, as UDP datagrams
     - ``endpoint``, ``port`` (``127.0.0.1:12345``)
   * - ``NotifierMongo``
     - each message, as a MongoDB document
     - ``endpoint`` (``mongodb://127.0.0.1:27017``)
   * - ``TranscriberKroko``
     - the audio, over a WebSocket
     - ``ws`` (``ws://localhost:6006``)
   * - ``PrompterOllama``
     - the prompt and the conversation
     - ``endpoint`` (``http://localhost:11434``)
   * - ``Warp``
     - each message, over gRPC, to a remote node
     - ``grpc_host``, ``grpc_port`` (``localhost:50051``)

Two more things reach the network, and neither carries your data:

- some nodes download their model the first time they run, from Hugging Face
  (the sherpa-onnx speech models, Whisper) or GitHub (the sherpa-onnx lexicon,
  YOLOX, ultralytics). Once the model is on disk they run offline;
  ``TranscriberWhisper`` with ``only_local`` (the default) never downloads;
- ``DetectorYolo`` uses ultralytics, which by default sends anonymous usage
  events to Google Analytics. Turn them off with
  ``yolo settings sync=False``.

Whether a deployment meets a regulation depends on how it is built and run,
not on the library alone: assessing it is a Meetecho service.

Limits to know before production
--------------------------------

- A full queue blocks the node upstream; nothing is dropped
  (`#268 <https://github.com/meetecho/juturna/issues/268>`_ asks for a mode
  that drops the oldest messages).
- The end of a stream is not passed downstream
  (`#269 <https://github.com/meetecho/juturna/issues/269>`_).
- A remote node (warp) talks gRPC without authentication or encryption: run
  remote nodes on a private network, or behind mTLS or a VPN
  (`#270 <https://github.com/meetecho/juturna/issues/270>`_).
