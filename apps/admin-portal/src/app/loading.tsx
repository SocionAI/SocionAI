import React from "react";
import { PageLoader } from "@socion/ui";

export default function RootLoading(): React.ReactElement {
  return (
    <PageLoader
      fullscreen
      title="Loading Admin Console..."
      subtitle="Synchronizing platform governance data"
    />
  );
}
