import { CircleHelp, Code, Info, MessageSquare, X, type LucideIcon } from "lucide-react";
import claude from "../frontend/langflow-skill-viewer/assistant/assets/claude-mark.svg";

export default function Icon({name, className}: {name: string; className?: string}) {
  if (name === "Claude") return <img src={claude} className={className} alt="" />;
  const Glyph = ({ Code, Info, MessageSquare, X } as Record<string, LucideIcon>)[name] ?? CircleHelp;
  return <Glyph className={className} aria-hidden="true" />;
}
