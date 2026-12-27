import { mount } from "svelte";
import "./styles/palette.css";
import "./lib/palette.svelte";
import "./app.css";
import "./styles/sovereign-tier.css";
import "./lib/polish.css";
import "./styles/holo-beams.css";
import App from "./App.svelte";

const app = mount(App, {
  target: document.getElementById("app")!,
});

export default app;