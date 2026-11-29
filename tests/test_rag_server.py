from student.mcp_servers import rag_server


class FakeCollection:
    def __init__(self):
        self.query_arguments = None

    def query(self, **kwargs):
        self.query_arguments = kwargs
        return {
            "documents": [["VIP segment details"]],
            "metadatas": [[{"title": "Customer segment glossary"}]],
        }

    def get(self, **kwargs):
        return {
            "metadatas": [
                {"title": "Returns policy", "file": "04_returns_policy.md"},
                {"title": "About ShopFlow", "file": "01_about_shopflow.md"},
            ]
        }


def test_search_docs_limits_results_and_returns_document_title(monkeypatch):
    collection = FakeCollection()
    monkeypatch.setattr(rag_server, "_collection", collection)

    result = rag_server.search_docs("VIP segment", k=99)

    assert collection.query_arguments["n_results"] == 5
    assert collection.query_arguments["query_texts"] == ["VIP segment"]
    assert "--- Customer segment glossary ---" in result
    assert "VIP segment details" in result


def test_search_docs_reports_empty_results(monkeypatch):
    class EmptyCollection(FakeCollection):
        def query(self, **kwargs):
            return {"documents": [[]], "metadatas": [[]]}

    monkeypatch.setattr(rag_server, "_collection", EmptyCollection())

    assert rag_server.search_docs("unknown topic") == "No matching documents found."


def test_list_docs_returns_titles_in_alphabetical_order(monkeypatch):
    monkeypatch.setattr(rag_server, "_collection", FakeCollection())

    result = rag_server.list_docs()

    assert result.index("About ShopFlow") < result.index("Returns policy")
