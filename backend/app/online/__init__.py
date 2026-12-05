"""optional online evidence for the enhanced retrieval mode

only permission-safe services are used here:
  gdelt       discovery of related coverage (headline, link, date, domain). gdelt's metadata is free for any use with
              attribution; the articles themselves are never fetched and never used to decide a verdict.
  factcheck   existing fact-checks from the google fact check tools api (rating, publisher, link). shown as context only.

the report recommends the guardian open platform for full text, but its terms on AI/text analysis could not be confirmed,
so no full text is fetched from it or from bbc/reuters/cnn. reliefweb needs a pre-approved appname, so it is not queried
either. both are left out on purpose rather than being added without a verified permission.
"""
