import { ChatWorkspace } from '@/components/chat-workspace';
export default async function Page({params}: {params: Promise<{sessionId: string}>}) {
  const {sessionId} = await params;
  return <ChatWorkspace key={sessionId} sessionId={sessionId}/>;
}
