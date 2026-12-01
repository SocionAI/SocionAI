// Vitest mock for react-native — no browser APIs needed
export const Platform = { OS: "ios" as const };
export const StyleSheet = { create: <T>(s: T): T => s };
export const View = "View";
export const Text = "Text";
export const TextInput = "TextInput";
export const TouchableOpacity = "TouchableOpacity";
export const Pressable = "Pressable";
export const ScrollView = "ScrollView";
export const FlatList = "FlatList";
export const ActivityIndicator = "ActivityIndicator";
export const useColorScheme = () => "light" as const;
export const AppState = {
  currentState: "active",
  addEventListener: (_event: string, _listener: (state: string) => void) => ({
    remove: () => undefined,
  }),
};
export const Alert = { alert: (_title: string, _msg?: string) => {} };
export const Image = "Image";
export const SafeAreaView = "SafeAreaView";
export default { Platform, StyleSheet };
