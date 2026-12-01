import libraryConfig from "./eslint.library.mjs";
import nextPlugin from "@next/eslint-plugin-next";

export default [...libraryConfig, nextPlugin.configs["core-web-vitals"]];
