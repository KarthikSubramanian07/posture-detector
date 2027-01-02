// Prints a 10 minute LiveKit room token for manual testing. Run from this folder:
//   node --env-file=posture_detector/.env.local token-generator.js
// The variables it needs are listed in posture_detector/.env.example.
import { AccessToken } from 'livekit-server-sdk';

const { LIVEKIT_API_KEY, LIVEKIT_API_SECRET } = process.env;

if (!LIVEKIT_API_KEY || !LIVEKIT_API_SECRET) {
  console.error(
    'LIVEKIT_API_KEY and LIVEKIT_API_SECRET must be set. ' +
      'Copy posture_detector/.env.example to posture_detector/.env.local and fill them in.'
  );
  process.exit(1);
}

const roomName = 'test-room'; // or any room name you want
const participantName = 'test-user'; // unique identity

const token = new AccessToken(LIVEKIT_API_KEY, LIVEKIT_API_SECRET, {
  identity: participantName,
  ttl: '10m', // token valid for 10 minutes
});

token.addGrant({
  roomJoin: true,
  room: roomName,
  canPublish: true,
  canSubscribe: true,
});

token.toJwt().then(jwt => {
  console.log('Your room token:', jwt);
});
