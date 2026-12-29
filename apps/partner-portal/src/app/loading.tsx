import React from "react";
import { PageLoader } from "@socion/ui";

export default function RootLoading(): React.ReactElement {
  return (
    <PageLoader
      fullscreen
      title="Loading Partner Portal..."
      subtitle="Preparing your client operations workspace"
    />
  );
}
