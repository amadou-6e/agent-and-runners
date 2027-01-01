import { createRoot } from "react-dom/client";
import { TraceWorkbench } from "./TraceWorkbench";
import "../shell/theme.css";
import "./styles.css";
document.documentElement.classList.toggle("dark", matchMedia("(prefers-color-scheme: dark)").matches);
createRoot(document.getElementById("root")!).render(<div className="h-dvh"><TraceWorkbench /></div>);
