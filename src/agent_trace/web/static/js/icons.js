import { h } from "preact";

function Svg({ size = 16, children, className = "" }) {
  return h(
    "svg",
    {
      width: size,
      height: size,
      viewBox: "0 0 24 24",
      fill: "none",
      stroke: "currentColor",
      "stroke-width": 1.75,
      "stroke-linecap": "round",
      "stroke-linejoin": "round",
      "aria-hidden": "true",
      class: className,
    },
    children
  );
}

export const IconBrand = ({ size = 16, className = "" } = {}) =>
  h(
    "svg",
    {
      width: size,
      height: size,
      viewBox: "0 0 64 64",
      fill: "currentColor",
      "aria-hidden": "true",
      class: className,
    },
    [
      h("rect", { x: 10, y: 14, width: 44, height: 8, rx: 4 }),
      h("rect", { x: 10, y: 28, width: 30, height: 8, rx: 4 }),
      h("rect", { x: 10, y: 42, width: 20, height: 8, rx: 4 }),
      h("circle", { cx: 46, cy: 46, r: 7 }),
    ]
  );

export const IconSessions = (p) =>
  Svg({
    ...p,
    children: [
      h("rect", { x: 3, y: 4, width: 18, height: 16, rx: 2 }),
      h("path", { d: "M3 10h18" }),
      h("path", { d: "M9 4v16" }),
    ],
  });

export const IconInfo = (p) =>
  Svg({
    ...p,
    children: [
      h("circle", { cx: 12, cy: 12, r: 9 }),
      h("path", { d: "M12 10v6" }),
      h("path", { d: "M12 7h.01" }),
    ],
  });

export const IconMenu = (p) =>
  Svg({
    ...p,
    children: [
      h("path", { d: "M4 7h16" }),
      h("path", { d: "M4 12h16" }),
      h("path", { d: "M4 17h16" }),
    ],
  });

export const IconSearch = (p) =>
  Svg({
    ...p,
    children: [
      h("circle", { cx: 11, cy: 11, r: 7 }),
      h("path", { d: "M20 20l-3.5-3.5" }),
    ],
  });

export const IconCopy = (p) =>
  Svg({
    ...p,
    children: [
      h("rect", { x: 9, y: 9, width: 11, height: 11, rx: 2 }),
      h("path", { d: "M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" }),
    ],
  });

export const IconCheck = (p) =>
  Svg({ ...p, children: h("path", { d: "M5 13l4 4L19 7" }) });

export const IconShield = (p) =>
  Svg({
    ...p,
    children: [
      h("path", { d: "M12 3l7 3v6c0 4.5-3 7.8-7 9-4-1.2-7-4.5-7-9V6l7-3z" }),
      h("path", { d: "M9 12l2 2 4-4" }),
    ],
  });

export const IconChevronRight = (p) =>
  Svg({ ...p, children: h("path", { d: "M9 6l6 6-6 6" }) });

export const IconClose = (p) =>
  Svg({
    ...p,
    children: [h("path", { d: "M18 6L6 18" }), h("path", { d: "M6 6l12 12" })],
  });

export const IconUser = (p) =>
  Svg({
    ...p,
    children: [
      h("circle", { cx: 12, cy: 8, r: 4 }),
      h("path", { d: "M5 20c0-3.5 3.1-6 7-6s7 2.5 7 6" }),
    ],
  });

export const IconBot = (p) =>
  Svg({
    ...p,
    children: [
      h("rect", { x: 4, y: 7, width: 16, height: 12, rx: 2 }),
      h("path", { d: "M12 3v4" }),
      h("circle", { cx: 9, cy: 13, r: 1 }),
      h("circle", { cx: 15, cy: 13, r: 1 }),
    ],
  });

export const IconTool = (p) =>
  Svg({
    ...p,
    children: h("path", {
      d: "M14.7 6.3a4 4 0 0 0-5.4 5.4l-5.6 5.6a2 2 0 1 0 2.8 2.8l5.6-5.6a4 4 0 0 0 5.4-5.4l-2.5 2.5-2.8-2.8 2.5-2.5z",
    }),
  });

export const IconAlert = (p) =>
  Svg({
    ...p,
    children: [
      h("path", { d: "M12 4l9 16H3L12 4z" }),
      h("path", { d: "M12 10v4" }),
      h("path", { d: "M12 17h.01" }),
    ],
  });

export const IconBookmark = (p) =>
  Svg({
    ...p,
    children: h("path", { d: "M6 4h12v16l-6-4-6 4V4z" }),
  });

export const IconSystem = (p) =>
  Svg({
    ...p,
    children: [
      h("circle", { cx: 12, cy: 12, r: 3 }),
      h("path", { d: "M12 2v3M12 19v3M2 12h3M19 12h3" }),
    ],
  });

export function KindIcon({ kind, size = 14 }) {
  if (kind === "user") return h(IconUser, { size });
  if (kind === "assistant") return h(IconBot, { size });
  if (kind === "tool_result") return h(IconTool, { size });
  if (kind === "error") return h(IconAlert, { size });
  if (kind === "checkpoint") return h(IconBookmark, { size });
  return h(IconSystem, { size });
}
