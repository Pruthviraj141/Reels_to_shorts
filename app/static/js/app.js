let activeJobId = null;
let pollInterval = null;

const stepMapping = {
  "RECEIVED": 1,
  "DOWNLOADING": 2,
  "EXTRACTING_METADATA": 3,
  "VALIDATING_VIDEO": 3,
  "GENERATING_CAPTION": 4,
  "UPLOADING_X": 5,
  "UPLOADING_YOUTUBE": 6,
  "UPLOADING_FACEBOOK": 7,
  "CLEANUP": 8,
  "SUCCESS": 9,
  "PARTIAL_SUCCESS": 9,
  "QUEUED": 9,
  "FAILED": 9
};

document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("publishForm");
  if (form) {
    form.addEventListener("submit", handlePublishSubmit);
  }

  const retryBtn = document.getElementById("retryBtn");
  if (retryBtn) {
    retryBtn.addEventListener("click", handleRetrySubmit);
  }

  const runNowBtn = document.getElementById("runNowBtn");
  if (runNowBtn) {
    runNowBtn.addEventListener("click", () => handleRunNowSubmit(activeJobId));
  }

  // Handle table "Run Now" buttons
  document.querySelectorAll(".run-now-btn").forEach(btn => {
    btn.addEventListener("click", (e) => {
      const jobId = e.target.getAttribute("data-job-id");
      if (jobId) {
        handleRunNowSubmit(jobId);
      }
    });
  });
});

async function handlePublishSubmit(e) {
  e.preventDefault();

  const sourceUrl = document.getElementById("source_url").value.trim();
  const userInstructions = document.getElementById("user_instructions").value.trim();
  const submitBtn = document.getElementById("submitBtn");

  if (!sourceUrl) {
    alert("Please enter a valid Instagram Reel URL.");
    return;
  }

  submitBtn.disabled = true;
  submitBtn.innerText = "Submitting Job...";

  try {
    const res = await fetch("/jobs", {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        source_url: sourceUrl,
        user_instructions: userInstructions,
        youtube_visibility: "public"
      })
    });

    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "Failed to create publishing job");
    }

    activeJobId = data.job_id;
    startJobTracking(activeJobId);
  } catch (err) {
    alert("Error: " + err.message);
    submitBtn.disabled = false;
    submitBtn.innerText = "DOWNLOAD & PUBLISH";
  }
}

async function handleRunNowSubmit(jobId) {
  if (!jobId) return;

  const btn = document.getElementById("runNowBtn");
  if (btn) {
    btn.disabled = true;
    btn.innerText = "Triggering Queue...";
  }

  try {
    const res = await fetch(`/jobs/${jobId}/run_now`, {
      method: "POST"
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "Failed to trigger queued job");
    }

    activeJobId = jobId;
    startJobTracking(activeJobId);
  } catch (err) {
    alert("Run Now Error: " + err.message);
    if (btn) {
      btn.disabled = false;
      btn.innerText = "⚡ Run Queued Job Now";
    }
  }
}

async function handleRetrySubmit() {
  if (!activeJobId) return;

  const retryBtn = document.getElementById("retryBtn");
  retryBtn.disabled = true;
  retryBtn.innerText = "Retrying Failed Destination...";

  try {
    const res = await fetch(`/jobs/${activeJobId}/retry`, {
      method: "POST"
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "Retry failed");
    }

    startJobTracking(activeJobId);
  } catch (err) {
    alert("Retry Error: " + err.message);
    retryBtn.disabled = false;
    retryBtn.innerText = "Retry Failed Destination";
  }
}

function startJobTracking(jobId) {
  const progressSection = document.getElementById("progressSection");
  const currentJobIdElem = document.getElementById("currentJobId");
  const resultsBox = document.getElementById("resultsBox");
  const errorMessageBanner = document.getElementById("errorMessageBanner");

  progressSection.style.display = "block";
  resultsBox.style.display = "none";
  errorMessageBanner.style.display = "none";
  currentJobIdElem.innerText = jobId;

  // Reset steps
  for (let i = 1; i <= 9; i++) {
    const stepEl = document.getElementById(`step-${i}`);
    if (stepEl) {
      stepEl.className = "step-item";
    }
  }

  if (pollInterval) {
    clearInterval(pollInterval);
  }

  pollInterval = setInterval(() => pollJobStatus(jobId), 1000);
  pollJobStatus(jobId);
}

async function pollJobStatus(jobId) {
  try {
    const res = await fetch(`/jobs/${jobId}/status`);
    if (!res.ok) {
      throw new Error("Failed to fetch job status");
    }

    const job = await res.json();
    updateUIWithJobData(job);

    if (job.status === "SUCCESS" || job.status === "PARTIAL_SUCCESS" || job.status === "FAILED" || job.status === "QUEUED") {
      clearInterval(pollInterval);
      pollInterval = null;
      document.getElementById("submitBtn").disabled = false;
      document.getElementById("submitBtn").innerText = "DOWNLOAD & PUBLISH";
    }
  } catch (err) {
    console.error("Polling error:", err);
  }
}

function updateUIWithJobData(job) {
  const statusPill = document.getElementById("currentOverallStatus");
  statusPill.innerText = job.status;

  const currentStepNum = stepMapping[job.status] || 1;
  for (let i = 1; i <= 9; i++) {
    const stepEl = document.getElementById(`step-${i}`);
    if (!stepEl) continue;

    if (i < currentStepNum || job.status === "SUCCESS") {
      stepEl.className = "step-item completed";
    } else if (i === currentStepNum && job.status !== "FAILED") {
      stepEl.className = "step-item active";
    } else {
      stepEl.className = "step-item";
    }
  }

  // Display results when publishing has progressed
  const resultsBox = document.getElementById("resultsBox");
  resultsBox.style.display = "block";

  const xContent = document.getElementById("xResultContent");
  if (job.x_status === "SUCCESS" && job.x_post_url) {
    xContent.innerHTML = `<span class="badge badge-success">Success</span> <a href="${job.x_post_url}" target="_blank" class="link">View Post</a>`;
  } else if (job.x_status === "SKIPPED") {
    xContent.innerHTML = `<span class="badge badge-neutral">Skipped</span>`;
  } else if (job.x_status === "FAILED") {
    xContent.innerHTML = `<span class="badge badge-neutral" style="color:#ef4444;">Failed</span>`;
  } else {
    xContent.innerHTML = `<span class="badge badge-neutral">${job.x_status}</span>`;
  }

  const ytContent = document.getElementById("ytResultContent");
  if (job.youtube_status === "SUCCESS" && job.youtube_video_url) {
    ytContent.innerHTML = `<span class="badge badge-success">Success</span> <a href="${job.youtube_video_url}" target="_blank" class="link">View Short</a>`;
  } else if (job.youtube_status === "QUEUED") {
    ytContent.innerHTML = `<span class="badge badge-neutral" style="color:#f59e0b;">Queued (Quota Reset)</span>`;
  } else if (job.youtube_status === "SKIPPED") {
    ytContent.innerHTML = `<span class="badge badge-neutral">Skipped</span>`;
  } else if (job.youtube_status === "FAILED") {
    ytContent.innerHTML = `<span class="badge badge-neutral" style="color:#ef4444;">Failed</span>`;
  } else {
    ytContent.innerHTML = `<span class="badge badge-neutral">${job.youtube_status}</span>`;
  }

  const fbContent = document.getElementById("fbResultContent");
  if (fbContent) {
    if (job.facebook_status === "SUCCESS" && job.facebook_post_url) {
      fbContent.innerHTML = `<span class="badge badge-success">Success</span> <a href="${job.facebook_post_url}" target="_blank" class="link">View Reel</a>`;
    } else if (job.facebook_status === "QUEUED") {
      fbContent.innerHTML = `<span class="badge badge-neutral" style="color:#f59e0b;">Queued (Rate Limit)</span>`;
    } else if (job.facebook_status === "SKIPPED") {
      fbContent.innerHTML = `<span class="badge badge-neutral">Skipped</span>`;
    } else if (job.facebook_status === "FAILED") {
      fbContent.innerHTML = `<span class="badge badge-neutral" style="color:#ef4444;">Failed</span>`;
    } else {
      fbContent.innerHTML = `<span class="badge badge-neutral">${job.facebook_status}</span>`;
    }
  }

  // Queue notice
  const queueNotice = document.getElementById("queueNoticeCard");
  const queueNoticeMsg = document.getElementById("queueNoticeMessage");
  if (job.status === "QUEUED" && queueNotice && queueNoticeMsg) {
    queueNotice.style.display = "block";
    queueNoticeMsg.innerText = `${job.queue_reason || 'Quota exceeded.'} Scheduled for retry: ${job.scheduled_for || 'Next 24h window'}`;
  } else if (queueNotice) {
    queueNotice.style.display = "none";
  }

  if (job.generated_x_caption || job.generated_youtube_title) {
    const capsCard = document.getElementById("generatedCaptionsCard");
    capsCard.style.display = "block";
    document.getElementById("displayXCaption").innerText = job.generated_x_caption || "N/A";
    document.getElementById("displayYtTitle").innerText = job.generated_youtube_title || "N/A";
  }

  const errorBanner = document.getElementById("errorMessageBanner");
  if (job.error_message) {
    errorBanner.style.display = "block";
    errorBanner.innerText = "API/Job Error: " + job.error_message;
  } else {
    errorBanner.style.display = "none";
  }

  const retryBox = document.getElementById("retryBox");
  const retryBtn = document.getElementById("retryBtn");
  const runNowBtn = document.getElementById("runNowBtn");

  if (job.status === "QUEUED") {
    if (retryBox) retryBox.style.display = "flex";
    if (retryBtn) retryBtn.style.display = "none";
    if (runNowBtn) {
      runNowBtn.style.display = "inline-block";
      runNowBtn.disabled = false;
      runNowBtn.innerText = "⚡ Run Queued Job Now";
    }
  } else if (job.status === "PARTIAL_SUCCESS" || (job.status === "FAILED" && (job.x_status === "FAILED" || job.youtube_status === "FAILED" || job.facebook_status === "FAILED"))) {
    if (retryBox) retryBox.style.display = "flex";
    if (retryBtn) {
      retryBtn.style.display = "inline-block";
      retryBtn.disabled = false;
      retryBtn.innerText = "Retry Failed Destination";
    }
    if (runNowBtn) runNowBtn.style.display = "none";
  } else {
    if (retryBox) retryBox.style.display = "none";
  }
}

