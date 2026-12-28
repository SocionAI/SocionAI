import React from "react";
import { Alert, Linking, Text, TouchableOpacity } from "react-native";
import { useCustomerMobile } from "../../customerSession";

export function CustomerBlogLink({ origin }: { origin?: string }): React.ReactElement | null {
  const { theme } = useCustomerMobile();
  if (!origin) return null;

  let blogUrl: string;
  try {
    const site = new URL(origin.trim());
    if ((site.protocol !== "https:" && !(__DEV__ && site.protocol === "http:")) || site.username || site.password) return null;
    blogUrl = new URL("/blog", site.origin).href;
  } catch {
    return null;
  }

  return (
    <TouchableOpacity
      accessibilityRole="link"
      accessibilityHint="Opens the Customer blog in your browser"
      onPress={() => {
        void Linking.openURL(blogUrl).catch(() => {
          Alert.alert("Could not open the blog", "Please try again later.");
        });
      }}
      style={{ minHeight: 44, justifyContent: "center", paddingHorizontal: 8 }}
    >
      <Text style={{ color: theme.primary, fontWeight: "600", textDecorationLine: "underline" }}>Blog</Text>
    </TouchableOpacity>
  );
}
