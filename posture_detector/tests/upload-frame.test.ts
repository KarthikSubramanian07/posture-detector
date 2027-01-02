import { existsSync, mkdtempSync, readFileSync, readdirSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { NextRequest } from 'next/server';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { POST } from '../app/api/upload-frame/route';

let root: string;
let project: string;

beforeEach(() => {
  root = mkdtempSync(join(tmpdir(), 'posture-'));
  project = join(root, 'a', 'b', 'project');
  vi.spyOn(process, 'cwd').mockReturnValue(project);
  vi.spyOn(console, 'log').mockImplementation(() => {});
});

afterEach(() => {
  vi.restoreAllMocks();
  rmSync(root, { recursive: true });
});

const upload = (fields: object, contentType = 'application/json') =>
  POST(
    new NextRequest('http://localhost/api/upload-frame', {
      method: 'POST',
      headers: { 'content-type': contentType },
      body: JSON.stringify({
        frameData: 'data:image/jpeg;base64,' + Buffer.from('picture').toString('base64'),
        sessionId: 'posturepal-1',
        frameNumber: 1,
        ...fields,
      }),
    })
  );

test('refuses a session id that leaves the storage folder', async () => {
  expect((await upload({ sessionId: '../../../../escaped' })).status).toBe(400);
  expect(readdirSync(root)).toEqual([]);
});

test('refuses the plain text request another website can send', async () => {
  expect((await upload({}, 'text/plain')).status).toBe(415);
  expect(existsSync(project)).toBe(false);
});

test('keeps one picture per session, the newest', async () => {
  await upload({});
  const response = await upload({
    frameNumber: 2,
    frameData: 'data:image/jpeg;base64,' + Buffer.from('newer').toString('base64'),
  });
  expect(response.status).toBe(200);
  const frames = join(project, 'storage', 'sessions', 'posturepal-1', 'frames');
  expect(readdirSync(frames)).toHaveLength(1);
  expect(readFileSync(join(frames, readdirSync(frames)[0]), 'utf8')).toBe('newer');
});
