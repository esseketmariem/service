// ╔══════════════════════════════════════════════════════════════╗
// ║   SPRING BOOT — Intégration avec le Microservice IA          ║
// ║   Fichier : TicketAIController.java                          ║
// ╚══════════════════════════════════════════════════════════════╝

package com.example.tickets.controller;

import com.example.tickets.dto.*;
import com.example.tickets.service.AITicketService;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;

/**
 * Contrôleur Spring Boot pour l'analyse IA des tickets.
 * Expose des endpoints REST appelés depuis Angular.
 * Délègue l'analyse au microservice Python/FastAPI via AITicketService.
 */
@RestController
@RequestMapping("/api/tickets")
@CrossOrigin(origins = {"http://localhost:4200"}) // Angular
public class TicketAIController {

    private static final Logger log = LoggerFactory.getLogger(TicketAIController.class);
    private final AITicketService aiTicketService;

    public TicketAIController(AITicketService aiTicketService) {
        this.aiTicketService = aiTicketService;
    }

    /**
     * Endpoint principal : analyse un ticket métier avec l'IA.
     * POST http://localhost:8080/api/tickets/analyze
     *
     * Body :
     * {
     *   "title": "Erreur paiement mobile",
     *   "description": "Le client ne peut pas payer...",
     *   "ticketId": "TKT-2024-001"
     * }
     */
    @PostMapping("/analyze")
    public ResponseEntity<AIAnalyzeResponseDTO> analyzeTicket(
            @RequestBody TicketRequestDTO request) {

        log.info("🎫 Analyse IA demandée pour ticket: '{}'", request.getTitle());

        try {
            AIAnalyzeResponseDTO response = aiTicketService.analyzeTicket(request);
            log.info("✅ Analyse réussie: {} systèmes détectés", response.getSystemsDetected().size());
            return ResponseEntity.ok(response);

        } catch (Exception e) {
            log.error("❌ Erreur lors de l'analyse IA: {}", e.getMessage());
            return ResponseEntity.internalServerError().build();
        }
    }

    /**
     * Analyse et crée automatiquement les tickets techniques en base.
     * POST http://localhost:8080/api/tickets/analyze-and-create
     */
    @PostMapping("/analyze-and-create")
    public ResponseEntity<List<TechnicalTicketDTO>> analyzeAndCreateTickets(
            @RequestBody TicketRequestDTO request) {

        log.info("🚀 Analyse + création automatique pour: '{}'", request.getTitle());

        AIAnalyzeResponseDTO aiResponse = aiTicketService.analyzeTicket(request);
        List<TechnicalTicketDTO> createdTickets = aiTicketService.createTechnicalTickets(aiResponse);

        log.info("✅ {} tickets techniques créés", createdTickets.size());
        return ResponseEntity.ok(createdTickets);
    }
}


// ────────────────────────────────────────────────────────────────────────────
// DTOs (Data Transfer Objects)
// ────────────────────────────────────────────────────────────────────────────

// Fichier : TicketRequestDTO.java
package com.example.tickets.dto;

public class TicketRequestDTO {
    private String title;
    private String description;
    private String ticketId;
    private String priority;

    // Getters & Setters
    public String getTitle() { return title; }
    public void setTitle(String title) { this.title = title; }
    public String getDescription() { return description; }
    public void setDescription(String description) { this.description = description; }
    public String getTicketId() { return ticketId; }
    public void setTicketId(String ticketId) { this.ticketId = ticketId; }
    public String getPriority() { return priority; }
    public void setPriority(String priority) { this.priority = priority; }
}

// Fichier : TechnicalTicketDTO.java
package com.example.tickets.dto;

public class TechnicalTicketDTO {
    private String system;
    private String title;
    private String description;
    private String priority;
    private String suggestedTeam;

    // Getters & Setters (lombok recommandé : @Data)
    public String getSystem() { return system; }
    public void setSystem(String system) { this.system = system; }
    public String getTitle() { return title; }
    public void setTitle(String title) { this.title = title; }
    public String getDescription() { return description; }
    public void setDescription(String description) { this.description = description; }
    public String getPriority() { return priority; }
    public void setPriority(String priority) { this.priority = priority; }
    public String getSuggestedTeam() { return suggestedTeam; }
    public void setSuggestedTeam(String suggestedTeam) { this.suggestedTeam = suggestedTeam; }
}

// Fichier : AIAnalyzeResponseDTO.java
package com.example.tickets.dto;

import java.util.List;
import java.time.LocalDateTime;

public class AIAnalyzeResponseDTO {
    private boolean success;
    private String ticketId;
    private String summary;
    private List<String> systemsDetected;
    private String rootCause;
    private List<TechnicalTicketDTO> technicalTickets;
    private String aiModel;
    private Double processingTimeMs;
    private LocalDateTime analyzedAt;

    // Getters & Setters
    public boolean isSuccess() { return success; }
    public void setSuccess(boolean success) { this.success = success; }
    public String getTicketId() { return ticketId; }
    public void setTicketId(String ticketId) { this.ticketId = ticketId; }
    public String getSummary() { return summary; }
    public void setSummary(String summary) { this.summary = summary; }
    public List<String> getSystemsDetected() { return systemsDetected; }
    public void setSystemsDetected(List<String> systemsDetected) { this.systemsDetected = systemsDetected; }
    public String getRootCause() { return rootCause; }
    public void setRootCause(String rootCause) { this.rootCause = rootCause; }
    public List<TechnicalTicketDTO> getTechnicalTickets() { return technicalTickets; }
    public void setTechnicalTickets(List<TechnicalTicketDTO> technicalTickets) { this.technicalTickets = technicalTickets; }
    public String getAiModel() { return aiModel; }
    public void setAiModel(String aiModel) { this.aiModel = aiModel; }
    public Double getProcessingTimeMs() { return processingTimeMs; }
    public void setProcessingTimeMs(Double processingTimeMs) { this.processingTimeMs = processingTimeMs; }
    public LocalDateTime getAnalyzedAt() { return analyzedAt; }
    public void setAnalyzedAt(LocalDateTime analyzedAt) { this.analyzedAt = analyzedAt; }
}
