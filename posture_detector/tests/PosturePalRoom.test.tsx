// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import PosturePalRoom from '../components/PosturePalRoom';

vi.mock('@livekit/components-react', () => ({
  useRoomContext: () => ({ state: 'connected' }),
  useTracks: () => [],
}));
vi.mock('livekit-client', () => ({ Track: { Source: { Camera: 'camera' } } }));

const BAD = { posture: 0, eye_strain: 6, neck_strain: 1, face_pitch: 1 };

let metrics: { status: number; body: object; delayMs: number };
let speakStatus: number;
let calls: string[];
let notifications: string[];
let pausedAudio: number;

const count = (path: string) => calls.filter((url) => url.includes(path)).length;
const seconds = (n: number) => act(() => vi.advanceTimersByTimeAsync(n * 1000));

beforeEach(() => {
  metrics = { status: 200, body: BAD, delayMs: 0 };
  speakStatus = 200;
  calls = [];
  notifications = [];
  pausedAudio = 0;

  vi.useFakeTimers();
  for (const method of ['log', 'warn', 'error'] as const) {
    vi.spyOn(console, method).mockImplementation(() => {});
  }
  vi.spyOn(HTMLVideoElement.prototype, 'videoWidth', 'get').mockReturnValue(640);
  vi.spyOn(HTMLVideoElement.prototype, 'videoHeight', 'get').mockReturnValue(480);
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({ drawImage() {} } as never);
  vi.spyOn(HTMLCanvasElement.prototype, 'toDataURL').mockReturnValue('data:image/jpeg;base64,AA==');
  URL.createObjectURL = () => 'blob:voice';
  URL.revokeObjectURL = () => {};

  vi.stubGlobal('Notification', class {
    static permission = 'granted';
    constructor(_title: string, options: { body: string }) {
      notifications.push(options.body);
    }
    close() {}
  });
  vi.stubGlobal('Audio', class {
    play() { return Promise.resolve(); }
    pause() { pausedAudio++; }
  });
  vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
    calls.push(url);
    if (url.includes('get_metrics')) {
      await new Promise<void>((resolve, reject) => {
        setTimeout(resolve, metrics.delayMs);
        init?.signal?.addEventListener('abort', () => reject(init.signal!.reason));
      });
      return Response.json(metrics.body, { status: metrics.status });
    }
    if (url.includes('ai_feedback')) return Response.json({ feedback: 'Sit back.' });
    if (url.includes('speak')) return new Response('voice', { status: speakStatus });
    return Response.json({});
  });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

test('bad posture shows, notifies and speaks the advice', async () => {
  render(<PosturePalRoom onStopRecording={() => {}} />);
  await seconds(6);
  expect(screen.getByText('Needs adjustment')).toBeTruthy();
  expect(notifications).toEqual(['Sit back.']);
  expect(count('/api/speak')).toBe(1);
});

test.each(['Pause', 'leaving the page'])('%s silences the frame being analysed', async (how) => {
  metrics.delayMs = 3000;
  const { unmount } = render(<PosturePalRoom onStopRecording={() => {}} />);
  await seconds(6);
  expect(count('get_metrics')).toBe(1);
  if (how === 'Pause') fireEvent.click(screen.getByRole('button', { name: 'Pause' }));
  else unmount();
  await seconds(10);
  expect(notifications).toEqual([]);
  expect(count('/api/speak')).toBe(0);
});

test('pausing stops a voice alert that is playing, and resuming starts again', async () => {
  render(<PosturePalRoom onStopRecording={() => {}} />);
  await seconds(6);
  fireEvent.click(screen.getByRole('button', { name: 'Pause' }));
  expect(pausedAudio).toBe(1);
  const before = count('get_metrics');
  await seconds(10);
  expect(count('get_metrics')).toBe(before);
  fireEvent.click(screen.getByRole('button', { name: 'Resume' }));
  await seconds(6);
  expect(count('get_metrics')).toBe(before + 1);
});

test('a failing voice service is asked once a minute, not for every frame', async () => {
  speakStatus = 500;
  render(<PosturePalRoom onStopRecording={() => {}} />);
  await seconds(31);
  expect(count('/api/speak')).toBe(1);
  await seconds(40);
  expect(count('/api/speak')).toBe(2);
});

test('waits for one frame before sending the next', async () => {
  metrics.delayMs = 14000;
  render(<PosturePalRoom onStopRecording={() => {}} />);
  await seconds(18);
  expect(count('get_metrics')).toBe(1);
  await seconds(8);
  expect(count('get_metrics')).toBe(2);
});

test('an invisible face is reported as such, not as good posture', async () => {
  metrics.body = { posture: null, eye_strain: null, neck_strain: null, face_pitch: null };
  render(<PosturePalRoom onStopRecording={() => {}} />);
  await seconds(6);
  expect(screen.getByText('Face not visible')).toBeTruthy();
  expect(notifications).toEqual([]);
  expect(count('/api/app.py')).toBe(0);
});

test('a failed reading is not reported as good posture', async () => {
  metrics.status = 500;
  metrics.body = { error: 'no model' };
  render(<PosturePalRoom onStopRecording={() => {}} />);
  await seconds(6);
  expect(screen.getByText('Waiting for first reading')).toBeTruthy();
});
