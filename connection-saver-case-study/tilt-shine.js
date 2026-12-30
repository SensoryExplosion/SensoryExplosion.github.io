if (!customElements.get('tilt-shine')) {
  customElements.define('tilt-shine', class extends HTMLElement {
    constructor() {
      super();
      const root = this.attachShadow({mode: 'open'});
      root.innerHTML = `
        <style>
          :host { display:block; perspective:var(--perspective, 1500px); touch-action:pan-y pinch-zoom; }
          .face {
            position:relative;
            overflow:hidden;
            border-radius:var(--radius, 20px);
            pointer-events:none;
            box-shadow:0 1px 3px #16221924, 0 8px 18px -8px #15251c24, 0 28px 54px -22px #12281b38;
            transform:rotateX(calc(var(--tilt, 7deg) * var(--y, 0)))
                      rotateY(calc(var(--tilt, 7deg) * var(--x, 0)));
            transition:transform 520ms cubic-bezier(.2,.8,.2,1), box-shadow 380ms;
          }
          ::slotted(img) { display:block; width:100%; height:auto; user-select:none; }
          .face::after {
            content:"";
            position:absolute;
            inset:0;
            border-radius:inherit;
            background:linear-gradient(to bottom right,
              #d4d4d880, #d4d4d8 50%, #d4d4d880);
            opacity:0;
            transition:opacity 320ms ease-out;
          }
          .active {
            transition-duration:150ms, 320ms;
            box-shadow:0 2px 6px #1622191c, 0 16px 30px -12px #15251c33, 0 38px 65px -24px #12281b42;
          }
          .active::after { opacity:calc(var(--shine, .42) * var(--intensity, 0)); transition-duration:150ms; }
          @media (prefers-reduced-motion: reduce), print {
            .face { transform:none; transition:none; }
            .face::after { display:none; }
            .active { box-shadow:0 8px 20px #15251c20; }
          }
        </style>
        <div class="face"><slot></slot></div>`;
      const face = root.querySelector('.face');
      const clamp = n => Math.max(-1, Math.min(1, n));
      // Measure the stationary host so the moving edges can't retrigger hover.
      const track = event => {
        if (!event.isPrimary) return;
        const rect = this.getBoundingClientRect();
        const x = clamp(2 * (event.clientX - rect.left) / rect.width - 1);
        const y = clamp(1 - 2 * (event.clientY - rect.top) / rect.height);
        face.style.setProperty('--x', x);
        face.style.setProperty('--y', y);
        // The reflection is fixed on the surface. Only its strength changes.
        face.style.setProperty('--intensity', Math.hypot(x, y) / Math.SQRT2);
        face.classList.add('active');
      };
      this.reset = () => {
        face.classList.remove('active');
        face.style.removeProperty('--x');
        face.style.removeProperty('--y');
        face.style.removeProperty('--intensity');
      };
      for (const type of ['pointerenter', 'pointerdown', 'pointermove'])
        this.addEventListener(type, track);
      for (const type of ['pointerleave', 'pointercancel'])
        this.addEventListener(type, this.reset);
      this.addEventListener('pointerup', e => {
        if (e.pointerType !== 'mouse') this.reset();
      });
    }
    connectedCallback() { window.addEventListener('blur', this.reset); }
    disconnectedCallback() {
      window.removeEventListener('blur', this.reset);
      this.reset();
    }
  });
}
