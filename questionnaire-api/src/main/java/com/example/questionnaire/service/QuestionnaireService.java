package com.example.questionnaire.service;

import com.example.questionnaire.model.Answer;
import com.example.questionnaire.model.Question;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

@Service
public class QuestionnaireService {

    private final List<Question> questions = List.of(
            new Question(1, "What is your name?"),
            new Question(2, "What is your age?"),
            new Question(3, "What is your occupation?"),
            new Question(4, "What city do you live in?"),
            new Question(5, "What is your preferred programming language?")
    );

    private final List<Answer> answers = new ArrayList<>();

    public List<Question> getQuestions() {
        return Collections.unmodifiableList(questions);
    }

    public void saveAnswers(List<Answer> incoming) {
        answers.addAll(incoming);
    }

    public List<Answer> getAnswers() {
        return Collections.unmodifiableList(answers);
    }
}
