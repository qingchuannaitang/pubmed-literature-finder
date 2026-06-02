import unittest

from pubmed_lit_finder.models import SearchSettings
from pubmed_lit_finder.ncbi import build_query, parse_pubmed_xml


SAMPLE_XML = """<?xml version="1.0"?>
<PubmedArticleSet>
  <PubmedArticle>
    <MedlineCitation>
      <PMID>12345</PMID>
      <Article>
        <Journal>
          <JournalIssue>
            <PubDate><Year>2024</Year></PubDate>
          </JournalIssue>
          <Title>Journal of Testing</Title>
        </Journal>
        <ArticleTitle>Example <i>PubMed</i> Article</ArticleTitle>
        <Abstract>
          <AbstractText Label="BACKGROUND">Background text.</AbstractText>
          <AbstractText>Plain abstract text.</AbstractText>
        </Abstract>
        <AuthorList>
          <Author>
            <LastName>Wang</LastName>
            <Initials>X</Initials>
          </Author>
          <Author>
            <CollectiveName>Example Group</CollectiveName>
          </Author>
        </AuthorList>
      </Article>
    </MedlineCitation>
    <PubmedData>
      <ArticleIdList>
        <ArticleId IdType="pubmed">12345</ArticleId>
        <ArticleId IdType="doi">10.1000/example</ArticleId>
      </ArticleIdList>
    </PubmedData>
  </PubmedArticle>
</PubmedArticleSet>
"""


class NCBITestCase(unittest.TestCase):
    def test_build_query_without_years(self):
        settings = SearchSettings(query="cancer immunotherapy")
        self.assertEqual(build_query(settings), "cancer immunotherapy")

    def test_build_query_with_years(self):
        settings = SearchSettings(query="COVID-19 vaccine[Title]", start_year=2020, end_year=2024)
        self.assertEqual(build_query(settings), "(COVID-19 vaccine[Title]) AND (2020:2024[dp])")

    def test_parse_pubmed_xml(self):
        articles = parse_pubmed_xml(SAMPLE_XML, query="example")
        self.assertEqual(len(articles), 1)
        article = articles[0]
        self.assertEqual(article.pmid, "12345")
        self.assertEqual(article.title, "Example PubMed Article")
        self.assertEqual(article.authors, ["Wang X", "Example Group"])
        self.assertEqual(article.journal, "Journal of Testing")
        self.assertEqual(article.publication_year, "2024")
        self.assertEqual(article.doi, "10.1000/example")
        self.assertIn("BACKGROUND: Background text.", article.abstract)
        self.assertEqual(article.pubmed_url, "https://pubmed.ncbi.nlm.nih.gov/12345/")


if __name__ == "__main__":
    unittest.main()
