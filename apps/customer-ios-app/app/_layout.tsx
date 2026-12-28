import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import React from "react";

export default function CustomerIosLayout(): React.ReactElement {
  return (
    <>
      <StatusBar style="auto" />
      <Stack screenOptions={{ headerShown: false, gestureEnabled: true }} />
    </>
  );
}
