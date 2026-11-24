---
name: mobile-expo-guidelines
description: React Native and Expo development conventions for iOS and Android cross-platform mobile client.
---

# Mobile Expo Guidelines

## Purpose
Guides development for `apps/mobile/`, the React Native customer and agency mobile companion app.

## Standards
- **Expo Router:** Use file-based routing inside `apps/mobile/app/`.
- **Styling:** Use NativeWind / Tailwind CSS classes for cross-platform visual consistency with web portals.
- **Offline Resilience:** Cache user feed and post drafts locally (e.g., using MMKV / SQLite) for offline drafting.
- **Push Notifications:** Use Expo Notifications for review alerts, publish approvals, and campaign metrics.
