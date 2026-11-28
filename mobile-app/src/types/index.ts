export interface AccountStatus {
  youtube: {
    connected: boolean;
    channel_name: string | null;
    channel_id: string | null;
  };
  facebook: {
    connected: boolean;
    page_name: string | null;
    page_id: string | null;
  };
  x: {
    connected: boolean;
    username: string | null;
  };
}

export interface Job {
  id: string;
  source_url: string;
  status: string;
  youtube_status: string;
  facebook_status: string;
  youtube_video_url?: string | null;
  facebook_post_url?: string | null;
  scheduled_for?: string | null;
  queue_reason?: string | null;
  queue_position?: number | null;
  error_message?: string | null;
  created_at: string;
}

export interface PendingShare {
  url: string | null;
  sharedText: string | null;
}

