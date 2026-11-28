// Vitest mock for expo-linking
export const createURL = (path: string): string => `damco-growth://${path}`;
export const openURL = async (_url: string): Promise<void> => {};
export const canOpenURL = async (_url: string): Promise<boolean> => true;
