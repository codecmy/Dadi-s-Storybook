export const config = {
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, '') || '',
  demoStoryId: import.meta.env.VITE_DEMO_STORY_ID || '',
  cognitoUserPoolId: import.meta.env.VITE_COGNITO_USER_POOL_ID || '',
  cognitoAppClientId: import.meta.env.VITE_COGNITO_APP_CLIENT_ID || '',
  cognitoRegion: import.meta.env.VITE_COGNITO_REGION || 'us-east-1',
};
