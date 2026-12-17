import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./styles/main.css";
import "./styles/hl.css";
import App from "./App.tsx";
import { installTextareaAutoGrow } from "./utils/autoGrowTextarea";

document.body.classList.add("hl");
installTextareaAutoGrow();

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>
);
