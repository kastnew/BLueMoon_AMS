package com.bluemoon.model;

import java.time.Instant;

/**
 * Thực thể Thông báo và Nội quy chung cư (Ánh xạ bảng notifications - UC017, UC018).
 */
public class Notification {
    private long id;
    private String title;
    private String content;
    private String type; // THONG_BAO, NOI_QUY, PHAT_HANH_PHI, XAC_NHAN_THANH_TOAN, NHAC_NO, KET_QUA_TICKET, CANH_BAO
    private String targetGroup; // ALL, ADMIN_BQT, THU_QUY, CU_DAN, HOUSEHOLD:<id>, USER:<id>
    private Long relatedEntityId;
    private Long publisherId;
    private String status; // DRAFT, PUBLISHED, REVOKED
    private Instant createdAt;

    public Notification() {}

    public long getId() { return id; }
    public void setId(long id) { this.id = id; }
    public String getTitle() { return title; }
    public void setTitle(String title) { this.title = title; }
    public String getContent() { return content; }
    public void setContent(String content) { this.content = content; }
    public String getType() { return type; }
    public void setType(String type) { this.type = type; }
    public String getTargetGroup() { return targetGroup; }
    public void setTargetGroup(String targetGroup) { this.targetGroup = targetGroup; }
    public Long getRelatedEntityId() { return relatedEntityId; }
    public void setRelatedEntityId(Long relatedEntityId) { this.relatedEntityId = relatedEntityId; }
    public Long getPublisherId() { return publisherId; }
    public void setPublisherId(Long publisherId) { this.publisherId = publisherId; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant createdAt) { this.createdAt = createdAt; }
}
