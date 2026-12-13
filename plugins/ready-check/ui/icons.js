const SVG = "http://www.w3.org/2000/svg";

const PATHS = {
  expand: "M15 3h6v6M21 3l-7 7M9 21H3v-6M3 21l7-7",
  drag: "M9 7l-5 5 5 5M15 7l5 5-5 5",
  play: "M7 4l13 8-13 8z",
  pause: "M8 5v14M16 5v14",
  more: "M12 5v.01M12 12v.01M12 19v.01",
  collapse: "M4 14h6v6M3 21l7-7M20 10h-6V4M14 10l7-7",
  download: "M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3",
  edit: "M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z",
  undo: "M9 14L4 9l5-5M4 9h10.5a5.5 5.5 0 0 1 0 11H11",
  copy: "M9 9h11v11H9zM5 15H4V4h11v1",
  check: "M5 12l5 5L20 7",
  remove: "M3 6h18M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6M10 11v6M14 11v6",
};

export function icon(name) {
  const svg = document.createElementNS(SVG, "svg");
  for (const [attribute, value] of Object.entries({
    viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", "stroke-width": "2",
    "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true",
  })) {
    svg.setAttribute(attribute, value);
  }
  svg.setAttribute("class", "widget-icon");
  const path = document.createElementNS(SVG, "path");
  path.setAttribute("d", PATHS[name]);
  svg.append(path);

  return svg;
}
