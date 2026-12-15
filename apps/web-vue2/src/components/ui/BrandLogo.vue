<template>
  <svg
    viewBox="0 0 64 64"
    :width="size"
    :height="size"
    fill="none"
    style="flex-shrink: 0"
    aria-hidden="true"
  >
    <defs v-if="variant === 'screen'">
      <radialGradient :id="gradId" cx="35%" cy="30%" r="70%">
        <stop offset="0%" stop-color="#8EE43B" />
        <stop offset="55%" stop-color="#48B824" />
        <stop offset="100%" stop-color="#227E18" />
      </radialGradient>
    </defs>

    <ellipse
      v-for="(dot, i) in dots"
      :key="i"
      :cx="dot.cx"
      :cy="dot.cy"
      :rx="dot.rx"
      :ry="dot.ry"
      :transform="`rotate(${dot.rot} ${dot.cx} ${dot.cy})`"
      :fill="variant === 'screen' ? `url(#${gradId})` : dot.printFill"
    />

    <path
      d="M36 21H33.5C31.84 21 30.5 22.34 30.5 24V27M50 21H52.5C54.16 21 55.5 22.34 55.5 24V27M36 45H33.5C31.84 45 30.5 43.66 30.5 42V39M50 45H52.5C54.16 45 55.5 43.66 55.5 42V39"
      stroke="#5A6068"
      stroke-width="3"
      stroke-linecap="round"
    />
    <template v-if="variant === 'screen'">
      <rect x="35" y="25.5" width="16" height="2.4" rx="1.2" fill="#5A6068" opacity="0.85" />
      <rect x="35" y="38.2" width="11.5" height="2.4" rx="1.2" fill="#5A6068" opacity="0.65" />
    </template>
    <rect x="28.5" y="31.8" width="29" height="2.5" rx="1.25" fill="#48B824" />
  </svg>
</template>

<script>
const DOTS = [
  { cx: 26.5, cy: 55, rx: 1.8, ry: 1.15, rot: -14, printFill: "#38A822" },
  { cx: 20.5, cy: 50.5, rx: 2.05, ry: 1.45, rot: -24, printFill: "#38A822" },
  { cx: 15.2, cy: 44.2, rx: 2.35, ry: 1.85, rot: -30, printFill: "#48B824" },
  { cx: 11.8, cy: 36.5, rx: 2.65, ry: 2.25, rot: -18, printFill: "#48B824" },
  { cx: 11.2, cy: 28, rx: 2.95, ry: 2.65, rot: -6, printFill: "#5FD02D" },
  { cx: 13.8, cy: 19.5, rx: 3.25, ry: 3.05, rot: 10, printFill: "#5FD02D" },
  { cx: 34.5, cy: 57, rx: 1.8, ry: 1.15, rot: -10, printFill: "#38A822" },
  { cx: 29, cy: 53, rx: 2.1, ry: 1.5, rot: -18, printFill: "#38A822" },
  { cx: 24, cy: 47.2, rx: 2.45, ry: 1.95, rot: -22, printFill: "#48B824" },
  { cx: 20.8, cy: 39.8, rx: 2.8, ry: 2.4, rot: -12, printFill: "#48B824" },
  { cx: 20, cy: 31.5, rx: 3.15, ry: 2.85, rot: -2, printFill: "#5FD02D" },
  { cx: 21.8, cy: 22.5, rx: 3.5, ry: 3.25, rot: 10, printFill: "#5FD02D" },
  { cx: 26.5, cy: 13.5, rx: 3.9, ry: 3.65, rot: 20, printFill: "#5FD02D" },
];

export default {
  name: "BrandLogo",
  props: {
    size: { type: [Number, String], default: 38 },
    variant: { type: String, default: "screen" },
  },
  data() {
    return {
      dots: DOTS,
      gradId: `iscan-dot-${this._uid}`,
    };
  },
};
</script>
