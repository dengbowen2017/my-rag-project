import httpx2

from .schemas import AnswerResponse


def ask(question: str, retriever: str) -> tuple[str, str]:
    try:
        response = httpx2.post(
            "http://127.0.0.1:8000/ask",
            json={"question": question, "retriever": retriever},
            timeout=90,
            trust_env=False,
        )
        if not response.is_success:
            return response.json()["error"]["message"], ""
        result = AnswerResponse.model_validate(response.json())
    except httpx2.TimeoutException:
        return "The local API timed out. Check the server and retry.", ""
    except httpx2.RequestError:
        return "Cannot reach the local API. Start the server and try again.", ""
    except (ValueError, KeyError, TypeError):
        return "Unexpected response from the local API.", ""

    if result.status == "no_results":
        return "No matching passages. Try different keywords or vector search.", ""
    if result.status == "insufficient_evidence":
        return "The retrieved passages do not provide enough evidence.", ""
    sources = "\n".join(
        f"[{c.id}] {c.filename}, p. {c.page}, passage {c.passage}" for c in result.citations
    )
    return result.answer, sources


def main():
    import gradio as gr

    with gr.Blocks(title="Ask the papers", analytics_enabled=False) as demo:
        gr.Markdown("# Ask the papers\nAsk one question in English about the local research papers.")
        question = gr.Textbox(label="Question", lines=2)
        method = gr.Radio(["keyword", "vector"], value="keyword", label="Retrieval")
        submit = gr.Button("Ask", variant="primary")
        answer = gr.Textbox(label="Answer", interactive=False, lines=4)
        sources = gr.Textbox(label="Citations", interactive=False, lines=2)
        submit.click(ask, [question, method], [answer, sources])
    demo.launch(server_name="127.0.0.1", server_port=7860, share=False)


if __name__ == "__main__":
    main()
