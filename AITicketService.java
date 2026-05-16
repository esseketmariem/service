// ╔══════════════════════════════════════════════════════════════╗
// ║   SPRING BOOT — Service de communication avec l'IA           ║
// ║   Fichier : AITicketService.java                             ║
// ║   Options : WebClient (réactif) OU RestTemplate (standard)   ║
// ╚══════════════════════════════════════════════════════════════╝

package com.example.tickets.service;

import com.example.tickets.dto.*;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.*;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestTemplate;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;

import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * Service Spring Boot pour communiquer avec le microservice IA Python/FastAPI.
 *
 * Deux approches disponibles :
 *   - RestTemplate  : synchrone (Spring MVC classique)
 *   - WebClient     : asynchrone/réactif (Spring WebFlux, recommandé)
 *
 * Configurez ai.service.url dans application.properties :
 *   ai.service.url=http://localhost:8000
 */
@Service
public class AITicketService {

    private static final Logger log = LoggerFactory.getLogger(AITicketService.class);

    @Value("${ai.service.url:http://localhost:8000}")
    private String aiServiceUrl;

    private final RestTemplate restTemplate;
    private final WebClient webClient;

    public AITicketService(RestTemplate restTemplate, WebClient.Builder webClientBuilder) {
        this.restTemplate = restTemplate;
        this.webClient = webClientBuilder
                .baseUrl(aiServiceUrl)
                .defaultHeader(HttpHeaders.CONTENT_TYPE, MediaType.APPLICATION_JSON_VALUE)
                .build();
    }


    // ════════════════════════════════════════════════════════
    //  OPTION 1 — RestTemplate (synchrone, plus simple)
    // ════════════════════════════════════════════════════════

    /**
     * Analyse un ticket via RestTemplate (appel synchrone).
     * Bloque le thread jusqu'à la réponse du microservice IA.
     *
     * @param request DTO du ticket à analyser
     * @return Réponse complète de l'IA
     */
    public AIAnalyzeResponseDTO analyzeTicket(TicketRequestDTO request) {
        String url = aiServiceUrl + "/api/v1/analyze";
        log.info("📡 Appel AI Service (RestTemplate) : POST {}", url);

        // Construire la requête HTTP
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);

        // Mapper vers le format attendu par l'API Python
        Map<String, String> body = Map.of(
            "title",       request.getTitle(),
            "description", request.getDescription(),
            "ticket_id",   request.getTicketId() != null ? request.getTicketId() : "",
            "priority",    request.getPriority() != null ? request.getPriority() : "MEDIUM"
        );

        HttpEntity<Map<String, String>> entity = new HttpEntity<>(body, headers);

        try {
            ResponseEntity<AIAnalyzeResponseDTO> response = restTemplate.exchange(
                url,
                HttpMethod.POST,
                entity,
                AIAnalyzeResponseDTO.class
            );

            log.info("✅ Réponse IA reçue : {} systèmes détectés",
                response.getBody() != null ? response.getBody().getSystemsDetected().size() : 0);

            return response.getBody();

        } catch (RestClientException e) {
            log.error("❌ Erreur appel AI Service: {}", e.getMessage());
            throw new RuntimeException("Le microservice IA est indisponible: " + e.getMessage(), e);
        }
    }


    // ════════════════════════════════════════════════════════
    //  OPTION 2 — WebClient (asynchrone, recommandé)
    // ════════════════════════════════════════════════════════

    /**
     * Analyse un ticket via WebClient (appel réactif).
     * Non-bloquant — idéal avec Spring WebFlux.
     *
     * @param request DTO du ticket à analyser
     * @return Réponse IA (bloque ici avec .block() pour compatibilité MVC)
     */
    public AIAnalyzeResponseDTO analyzeTicketReactive(TicketRequestDTO request) {
        log.info("📡 Appel AI Service (WebClient) : POST /api/v1/analyze");

        Map<String, String> body = Map.of(
            "title",       request.getTitle(),
            "description", request.getDescription(),
            "ticket_id",   request.getTicketId() != null ? request.getTicketId() : "",
            "priority",    request.getPriority() != null ? request.getPriority() : "MEDIUM"
        );

        try {
            AIAnalyzeResponseDTO response = webClient.post()
                .uri("/api/v1/analyze")
                .bodyValue(body)
                .retrieve()
                .onStatus(
                    HttpStatusCode::is5xxServerError,
                    clientResponse -> clientResponse.bodyToMono(String.class)
                        .map(errorBody -> new RuntimeException("AI Service erreur 5xx: " + errorBody))
                )
                .bodyToMono(AIAnalyzeResponseDTO.class)
                .timeout(Duration.ofSeconds(120))  // Timeout 2min pour le LLM
                .block();

            log.info("✅ Analyse réactive réussie");
            return response;

        } catch (WebClientResponseException e) {
            log.error("❌ WebClient erreur HTTP {}: {}", e.getStatusCode(), e.getResponseBodyAsString());
            throw new RuntimeException("Erreur AI Service: " + e.getMessage(), e);
        }
    }


    // ════════════════════════════════════════════════════════
    //  CRÉATION DES TICKETS TECHNIQUES EN BASE
    // ════════════════════════════════════════════════════════

    /**
     * Persiste les tickets techniques générés par l'IA en base de données.
     * À connecter avec votre repository JPA.
     *
     * @param aiResponse Réponse complète du microservice IA
     * @return Liste des tickets techniques créés
     */
    public List<TechnicalTicketDTO> createTechnicalTickets(AIAnalyzeResponseDTO aiResponse) {
        List<TechnicalTicketDTO> createdTickets = new ArrayList<>();

        if (aiResponse == null || !aiResponse.isSuccess()) {
            log.warn("⚠️ Réponse IA invalide, aucun ticket créé");
            return createdTickets;
        }

        log.info("🎫 Création de {} tickets techniques...", aiResponse.getTechnicalTickets().size());

        for (TechnicalTicketDTO techTicket : aiResponse.getTechnicalTickets()) {
            try {
                // ─── À implémenter selon votre modèle JPA ──────────────────
                // TechnicalTicketEntity entity = new TechnicalTicketEntity();
                // entity.setSystem(techTicket.getSystem());
                // entity.setTitle(techTicket.getTitle());
                // entity.setDescription(techTicket.getDescription());
                // entity.setPriority(techTicket.getPriority());
                // entity.setSuggestedTeam(techTicket.getSuggestedTeam());
                // entity.setStatus("OPEN");
                // entity.setCreatedAt(LocalDateTime.now());
                // TechnicalTicketEntity saved = ticketRepository.save(entity);
                // ─────────────────────────────────────────────────────────────

                // Pour la démo, on retourne directement le DTO
                createdTickets.add(techTicket);
                log.info("  ✅ Ticket créé → [{}] {}", techTicket.getSystem(), techTicket.getTitle());

            } catch (Exception e) {
                log.error("  ❌ Échec création ticket [{}]: {}", techTicket.getSystem(), e.getMessage());
            }
        }

        log.info("🏁 {} / {} tickets techniques créés avec succès",
            createdTickets.size(), aiResponse.getTechnicalTickets().size());

        return createdTickets;
    }
}


// ════════════════════════════════════════════════════════════════
//  Configuration Spring Boot (application.properties)
// ════════════════════════════════════════════════════════════════

/*
# ─── Microservice IA ──────────────────────────────────────────
ai.service.url=http://localhost:8000

# ─── PostgreSQL ───────────────────────────────────────────────
spring.datasource.url=jdbc:postgresql://localhost:5432/tickets_db
spring.datasource.username=admin
spring.datasource.password=password
spring.jpa.hibernate.ddl-auto=update
spring.jpa.show-sql=true

# ─── Serveur ──────────────────────────────────────────────────
server.port=8080
spring.application.name=ticket-manager

# ─── Timeout RestTemplate ─────────────────────────────────────
spring.mvc.async.request-timeout=130000
*/


// ════════════════════════════════════════════════════════════════
//  Configuration Beans (SpringConfig.java)
// ════════════════════════════════════════════════════════════════

/*
@Configuration
public class SpringConfig {

    @Bean
    public RestTemplate restTemplate() {
        // Timeout de 2 minutes pour attendre la réponse du LLM
        HttpComponentsClientHttpRequestFactory factory =
            new HttpComponentsClientHttpRequestFactory();
        factory.setConnectTimeout(5000);
        factory.setReadTimeout(130000);
        return new RestTemplate(factory);
    }

    @Bean
    public WebClient.Builder webClientBuilder() {
        return WebClient.builder();
    }
}
*/
