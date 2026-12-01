// Vitest mock for expo-router
export const useRouter = () => ({
  push: (_href: string) => {},
  replace: (_href: string) => {},
  back: () => {},
  setParams: (_params: Record<string, string | undefined>) => {},
});
export const useLocalSearchParams = () => ({});
export const usePreventRemove =
  (_prevent: boolean, _callback?: unknown) => () =>
    undefined;
export const useSegments = (): string[] => [];
export const usePathname = (): string => "/";
export const Link = ({ children }: { children: unknown }) => children;
export const Tabs = Object.assign(() => null, { Screen: () => null });
export const Stack = Object.assign(() => null, { Screen: () => null });
export const Redirect = (_props: { href: string }) => null;
export const Slot = () => null;
