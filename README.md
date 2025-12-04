# Web_scraping
This is repository is for building a web scraping project for course: Data Management for Business Analytics (355.575)

Group 8
Members: Jaakko Ylinen, Luca Frattolin, Ilaria Visentin, Edin Karamujic
Website: Idealo 'https://www.idealo.de/'
Product category: Hifi amplifiers (Hifi-Verstärker)

Basic imports for the project:

import time
import requests
import pandas as pd    #for dataframe
from lxml import html  #gives XPath support

Basic steps for building the project:
1. Choose an overview URL that lists the items you care about (category, search, or brand page).  
2. Fetch and parse the HTML of that overview page.  
3. From the overview page, extract either all product data directly or all links to individual product pages.  
4. If using detail pages, loop over those links, fetch and parse each product page.  
5. On each page (overview or detail), locate the product containers and extract fields like name, price, and other attributes.  
6. Store each product’s data as a row in a data structure (e.g., list of dicts, then a DataFrame).  
7. Repeat for all relevant pages (handling pagination) and then save the combined dataset (e.g., to CSV).

R commands in Python: 
`read_html()` → `requests.get(...); html.fromstring(response.content)`  – downloads a web page and parses its HTML into a DOM tree.  

`html_nodes(..., xpath = "...")` → `tree.xpath("...")`  – selects specific elements from the HTML using an XPath expression.  

`html_attr(..., "href")` → `node.get("href")` in a list comprehension  – extracts the value of an attribute (like a link’s `href`) from each selected element.  

`html_text()` → `element.text_content().strip()`  – gets the visible text content from an HTML element and removes extra whitespace.  

`Sys.sleep()` → `time.sleep()`  – pauses the program for a given number of seconds between requests.  

`data.frame(...)` → `pd.DataFrame(...)`  – creates a table-like data structure to store the scraped data in rows and columns.