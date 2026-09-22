import { useRef } from 'react';

/**
 * Hook to handle audio playback of base64 encoded audio data.
 * Ensures proper memory management and provides a promise-based play interface.
 */
export function useVoicePlayback() {
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const currentUrlRef = useRef<string | null>(null);

  const stop = () => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }
    if (currentUrlRef.current) {
      URL.revokeObjectURL(currentUrlRef.current);
      currentUrlRef.current = null;
    }
  };

  const play = async (base64Data: string, mimeType: string, onEnded: () => void): Promise<void> => {
    // Stop any existing playback
    stop();

    try {
      // Convert base64 to Blob
      const byteCharacters = atob(base64Data);
      const byteNumbers = new Array(byteCharacters.length);
      for (let i = 0; i < byteCharacters.length; i++) {
        byteNumbers[i] = byteCharacters.charCodeAt(i);
      }
      const byteArray = new Uint8Array(byteNumbers);
      const blob = new Blob([byteArray], { type: mimeType });
      const url = URL.createObjectURL(blob);
      currentUrlRef.current = url;

      // Create and configure Audio element
      const audio = new Audio(url);
      audioRef.current = audio;

      return new Promise((resolve, reject) => {
        audio.onended = () => {
          URL.revokeObjectURL(url);
          currentUrlRef.current = null;
          onEnded();
        };

        audio.onerror = (e) => {
          URL.revokeObjectURL(url);
          currentUrlRef.current = null;
          reject(e);
        };

        audio.play()
          .then(() => resolve())
          .catch((err) => {
            URL.revokeObjectURL(url);
            currentUrlRef.current = null;
            reject(err);
          });
      });
    } catch (error) {
      if (currentUrlRef.current) {
        URL.revokeObjectURL(currentUrlRef.current);
        currentUrlRef.current = null;
      }
      throw error;
    }
  };

  return { play, stop };
}
