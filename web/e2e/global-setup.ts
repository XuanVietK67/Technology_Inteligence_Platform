import { startMock } from "./mock-api";

export const MOCK_PORT = 4010;

export default async function globalSetup(): Promise<() => Promise<void>> {
  const server = await startMock(MOCK_PORT);

  return async () => {
    await new Promise<void>((resolve, reject) => {
      server.close((error) => (error ? reject(error) : resolve()));
    });
  };
}
