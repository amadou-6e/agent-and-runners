import { CircleHelp, Code, Info, MessageSquare, X, Download, RefreshCcw, Copy, Check, type LucideIcon } from "lucide-react";
import claude from "../frontend/langflow-skill-viewer/assistant/assets/claude-mark.svg";

export default function Icon({name, className}: {name: string; className?: string}) {
  if (name === "Claude") return <img src={claude} className={`${className ?? ""} rounded-[22.6%] bg-[#d77655]`} alt="" />;
  const Glyph = ({ Code, Info, MessageSquare, X, Download, RefreshCcw, Copy, Check } as Record<string, LucideIcon>)[name] ?? CircleHelp;
  return <Glyph className={className} aria-hidden="true" />;
}
