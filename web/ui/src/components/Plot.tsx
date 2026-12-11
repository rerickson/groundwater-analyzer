import Plotly from "plotly.js-dist-min";
import createPlotlyComponent from "react-plotly.js/factory";
import { useEffect, useRef, useState } from "react";
import type { CSSProperties } from "react";

// Plotly bundle wired into React once.
export const Plot = createPlotlyComponent(Plotly);

/** Measure the width of a container so charts with a fixed vertical exaggeration
 *  or equal aspect ratio can compute their height. */
export function useWidth<T extends HTMLElement>(): [React.RefObject<T | null>, number] {
  const ref = useRef<T | null>(null);
  const [w, setW] = useState(900);
  useEffect(() => {
    if (!ref.current) return;
    const ro = new ResizeObserver((e) => setW(Math.max(320, Math.floor(e[0].contentRect.width))));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return [ref, w];
}

export const plotConfig = {
  displaylogo: false,
  responsive: true,
  modeBarButtonsToRemove: ["lasso2d", "select2d", "autoScale2d"],
  toImageButtonOptions: { format: "png", scale: 2 },
} as const;

export function Card(props: { title?: string; right?: React.ReactNode; children: React.ReactNode; style?: CSSProperties }) {
  return (
    <section className="card" style={props.style}>
      {(props.title || props.right) && (
        <header className="card-h">
          <h3>{props.title}</h3>
          <div>{props.right}</div>
        </header>
      )}
      {props.children}
    </section>
  );
}

export function Empty(props: { children: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div className="empty">
      <p>{props.children}</p>
      {props.action}
    </div>
  );
}
