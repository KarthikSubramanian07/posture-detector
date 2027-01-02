import { NextRequest, NextResponse } from 'next/server';
import { writeFile, mkdir, rename } from 'fs/promises';
import { join } from 'path';
import { existsSync } from 'fs';

export async function POST(request: NextRequest) {
  console.log('🔵 Upload frame endpoint called');
  
  // Other websites cannot send JSON here without a CORS permission we never give.
  if (!request.headers.get('content-type')?.startsWith('application/json')) {
    return NextResponse.json({ error: 'Expected JSON' }, { status: 415 });
  }

  try {
    const body = await request.json();
    console.log('📦 Received frame upload request:', {
      hasFrameData: !!body.frameData,
      sessionId: body.sessionId,
      frameNumber: body.frameNumber
    });
    
    const { frameData, sessionId, frameNumber } = body;

    if (!frameData || !sessionId || frameNumber === undefined) {
      console.log('❌ Missing required fields');
      return NextResponse.json(
        { error: 'Missing required fields' },
        { status: 400 }
      );
    }

    // It becomes a folder name.
    if (!/^(posturepal|session)-\d+$/.test(sessionId)) {
      return NextResponse.json(
        { error: 'Invalid sessionId' },
        { status: 400 }
      );
    }

    const cwd = process.cwd();
    console.log('📁 Working directory:', cwd);

    const sessionDir = join(cwd, 'storage', 'sessions', sessionId);
    const storageDir = join(sessionDir, 'frames');
    console.log('📂 Target directory:', storageDir);
    
    if (!existsSync(storageDir)) {
      console.log('📁 Creating directory...');
      await mkdir(storageDir, { recursive: true });
      console.log('✅ Directory created');
    }

    const base64Data = frameData.replace(/^data:image\/\w+;base64,/, '');
    const buffer = Buffer.from(base64Data, 'base64');

    // The metrics service only reads the newest picture, so a session keeps just one.
    const filename = 'latest.jpg';
    const filepath = join(storageDir, filename);
    
    console.log('💾 Saving file:', filename);
    // Renaming swaps the picture in one step: a reader never sees half a file.
    const incoming = join(sessionDir, 'incoming.jpg');
    await writeFile(incoming, buffer);
    await rename(incoming, filepath);

    console.log(`✅ Frame saved: ${filename} (${buffer.length} bytes)`);

    return NextResponse.json({
      success: true,
      filename,
      filepath: filepath.replace(cwd, ''),
      size: buffer.length,
      frameNumber,
    });

  } catch (error) {
    console.error('❌ Error saving frame:', error);
    return NextResponse.json(
      { error: 'Failed to save frame', details: String(error) },
      { status: 500 }
    );
  }
}