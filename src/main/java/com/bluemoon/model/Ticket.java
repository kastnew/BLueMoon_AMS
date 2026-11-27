package com.bluemoon.model;

import java.time.Instant;

/**
 * Thực thể Yêu cầu hoặc Phản ánh (Ticket - Ánh xạ bảng tickets - UC008, UC009).
 */
public class Ticket {
    private long id;
    private String type; // SAI_PHI, NHAN_KHAU, HO_CAN_HO, TAM_TRU_TAM_VANG, KHAC
    private String title;
    private String content;
    private long householdId;
    private long authorId;
    private String proposedData;
    private String status; // PENDING, NEED_INFO, APPROVED, REJECTED
    private String response;
    private Long handlerId;
    private Instant createdAt;
    private Instant respondedAt;

    public Ticket() {}

    public long getId() { return id; }
    public void setId(long id) { this.id = id; }
    public String getType() { return type; }
    public void setType(String type) { this.type = type; }
    public String getTitle() { return title; }
    public void setTitle(String title) { this.title = title; }
    public String getContent() { return content; }
    public void setContent(String content) { this.content = content; }
    public long getHouseholdId() { return householdId; }
    public void setHouseholdId(long householdId) { this.householdId = householdId; }
    public long getAuthorId() { return authorId; }
    public void setAuthorId(long authorId) { this.authorId = authorId; }
    public String getProposedData() { return proposedData; }
    public void setProposedData(String proposedData) { this.proposedData = proposedData; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public String getResponse() { return response; }
    public void setResponse(String response) { this.response = response; }
    public Long getHandlerId() { return handlerId; }
    public void setHandlerId(Long handlerId) { this.handlerId = handlerId; }
    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant createdAt) { this.createdAt = createdAt; }
    public Instant getRespondedAt() { return respondedAt; }
    public void setRespondedAt(Instant respondedAt) { this.respondedAt = respondedAt; }
}
