import React from "react";
import { THEME_INITIALIZATION_SCRIPT } from "../theme";

/** Applies the saved preference before either portal paints its first page. */
export function ThemeScript({ nonce }: { nonce?: string }): React.ReactElement {
  return (
    <script
      nonce={nonce}
      dangerouslySetInnerHTML={{ __html: THEME_INITIALIZATION_SCRIPT }}
    />
  );
}
