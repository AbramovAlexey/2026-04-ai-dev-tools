package com.example.questionnaire.controller;

import com.example.questionnaire.model.Answer;
import com.example.questionnaire.model.Question;
import com.example.questionnaire.service.QuestionnaireService;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
public class QuestionnaireController {

    private final QuestionnaireService service;

    public QuestionnaireController(QuestionnaireService service) {
        this.service = service;
    }

    @GetMapping("/questions")
    public List<Question> getQuestions() {
        return service.getQuestions();
    }

    @PostMapping("/answers")
    public ResponseEntity<Void> submitAnswers(@RequestBody List<Answer> answers) {
        service.saveAnswers(answers);
        return ResponseEntity.ok().build();
    }
}
