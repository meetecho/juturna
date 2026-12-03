(() => {
  const SCENES = [
    ['Fast prototyping',
      'Describe a pipeline in JSON and run it: Juturna builds the nodes and wires them together.'],
    ['Modular',
      'Nodes compose into a graph. Add a branch or swap a node by changing the configuration, without touching the rest.'],
    ['Write your own node',
      'A node is one Python class: implement update(), transmit the result, and use it in any pipeline.'],
    ['Doesn’t stop at the prototype',
      'With warp, a heavy node moves to a GPU server and scales across replicas. The pipeline you prototyped is the one you deploy.',
      'Remote nodes run on a private network for now; secured deployments are a Meetecho service.'],
    ['Audio, video and data, in real time',
      'Sources, AI nodes and destinations for every kind of stream, plus the ones you write. Messages flow through the graph as they arrive.'],
  ];
  const STEP_MS = 5500;

  function init(root) {
    const head = root.querySelector('.jh-head');
    const svgs = root.querySelectorAll('svg');
    const dots = root.querySelectorAll('.jh-nav [data-go]');
    const pauseBtn = root.querySelector('.jh-pause');
    const els = [...root.querySelectorAll('[data-show], [data-hl]')];
    const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    let scene = 0;
    let timer = null;
    let paused = reduced;
    let hovered = false;
    let headTimer = null;

    const inRange = (spec, n) => {
      const [a, b = a] = spec.split('-').map(Number);
      return n >= a && n <= b;
    };

    function show(n) {
      scene = n;
      root.dataset.scene = n;
      for (const el of els) {
        if (el.dataset.show) {
          el.classList.toggle('jh-on', inRange(el.dataset.show, n));
        }
        el.classList.toggle('jh-hl', el.dataset.hl === String(n));
      }
      dots.forEach((d, i) => d.setAttribute('aria-current', i === n));
      head.classList.add('jh-fade');
      clearTimeout(headTimer);
      headTimer = setTimeout(() => {
        root.querySelector('.jh-step').textContent = n + 1;
        root.querySelector('.jh-title').textContent = SCENES[n][0];
        root.querySelector('.jh-def').textContent = SCENES[n][1];
        root.querySelector('.jh-note').textContent = SCENES[n][2] || '';
        head.classList.remove('jh-fade');
      }, reduced ? 0 : 300);
    }

    function schedule() {
      clearTimeout(timer);
      if (!paused && !hovered) {
        timer = setTimeout(() => {
          show((scene + 1) % SCENES.length);
          schedule();
        }, STEP_MS);
      }
    }

    function setPaused(p) {
      paused = p;
      pauseBtn.setAttribute('aria-pressed', p);
      svgs.forEach((s) => (p ? s.pauseAnimations() : s.unpauseAnimations()));
      schedule();
    }

    dots.forEach((d, i) => d.setAttribute('aria-label', SCENES[i][0]));
    dots.forEach((d) => d.addEventListener('click', () => {
      show(Number(d.dataset.go));
      schedule();
    }));
    pauseBtn.addEventListener('click', () => setPaused(!paused));
    svgs.forEach((s) => {
      // touch fires enter without a matching leave: pause on hover for mice only
      s.addEventListener('pointerenter', (e) => {
        if (e.pointerType === 'mouse') { hovered = true; schedule(); }
      });
      s.addEventListener('pointerleave', () => { hovered = false; schedule(); });
    });

    show(reduced ? SCENES.length - 1 : 0);
    setPaused(paused);
  }

  const start = () => document.querySelectorAll('.jh').forEach(init);
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }
})();
