import { registerPlugin } from '@capacitor/core';
export interface EnrollmentPlugin {
  generateKeyPair(): Promise<{ publicKeyPem: string }>;
  signNonce(options: { nonce: string }): Promise<{ signature: string }>;
  deleteKey(): Promise<void>;
}
const Enrollment = registerPlugin<EnrollmentPlugin>('Enrollment');
export default Enrollment;
