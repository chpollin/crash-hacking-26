/**
 * Entry of the page: registers the views, then starts the shared shell. A further view (a
 * categorial or relational one) is one more import here.
 */
import "./geo/index.js";
import "./ohne-ort/index.js";
import { start } from "./shared/app.js";

start();
