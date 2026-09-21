/**
 * Vision API
 */

import { getApiClient } from './client';
import type { VisionAnalyzeResponse } from './types';

export const visionApi = {
  /**
   * Analyze an image
   */
  async analyze(imageFile: File, instruction?: string): Promise<VisionAnalyzeResponse> {
    const client = getApiClient();
    const formData = new FormData();
    formData.append('image', imageFile);
    if (instruction) {
      formData.append('instruction', instruction);
    }
    return client.upload<VisionAnalyzeResponse>('/vision/analyze', formData);
  },
};
