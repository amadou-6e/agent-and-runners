import { createRoot } from "react-dom/client";
import { AgentTraceViewer } from "./AgentTraceViewer";
import type { AgentTraceArtifact } from "./models";

/** Mount into a host-owned element without requiring the surrounding app to use React. */
export function mountAgentTrace(element: HTMLElement, artifact: AgentTraceArtifact) {
  const root = createRoot(element);
  root.render(<AgentTraceViewer artifact={artifact} />);
  return {
    update(next: AgentTraceArtifact) { root.render(<AgentTraceViewer artifact={next} />); },
    destroy() { root.unmount(); },
  };
}
