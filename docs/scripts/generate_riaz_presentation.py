import os
import re
import copy
import io
import json
import shutil
import subprocess
import sys
from datetime import datetime
import pptx
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION

TEMPLATE_FONT = 'Times New Roman'  # matches university template typography throughout
ACCENT_GREEN = RGBColor(0x70, 0xAD, 0x47)  # theme accent6 - matches template's actual brand palette
HEADER_COLOR = RGBColor(0, 51, 102)
BODY_COLOR = RGBColor(51, 51, 51)
SUBDETAIL_COLOR = RGBColor(95, 95, 95)
CODE_COLOR = RGBColor(80, 80, 80)
CODE_FONT = 'Consolas'



# Bangla speaker notes, one per slide, keyed by the title passed to
# add_content_slide(). They are delivery cues — what to say and in what order —
# not a script to read out. Presenter view shows them; the projected slide
# does not.
SPEAKER_NOTES = {
"Outline": """আজ প্রথমে সমস্যাটি তুলে ধরব। এরপর AEGIS আর্কিটেকচার কীভাবে কাজ করে এবং কীভাবে এর মূল্যায়ন করেছি, তা আলোচনা করব।""",
"Introduction": """ই-কমার্স সিস্টেমে প্রচুর ডেটা থাকলেও ড্যাশবোর্ড সাধারণত আগে থেকে তৈরি প্রশ্নের উত্তর দেয়। নতুন ধরনের বিশ্লেষণের জন্য প্রায়ই ডেভেলপারের সাহায্য লাগে। LLM এই ব্যবধান কমাতে পারে, কিন্তু তাকে সরাসরি SQL লিখতে দিলে নিরাপত্তা ও সঠিকতার ঝুঁকি তৈরি হয়। AEGIS-এ মডেল প্রশ্নের উদ্দেশ্য বোঝে, SQL লেখে না।""",
"Problem Statement": """সাধারণ ভাষা থেকে report তৈরিতে তিনটি সমস্যা আছে। প্রথমত, মডেল নিজে SQL লিখলে এমন টেবিল বা সম্পর্ক ব্যবহার করতে পারে যা নেই, কিংবা data বদলানোর নির্দেশ দিতে পারে। দ্বিতীয়ত, query চললেও অর্থ ভুল হতে পারে; যেমন refund মানে টাকার পরিমাণ, না refund হওয়া order-এর সংখ্যা। তৃতীয়ত, report-এর সংজ্ঞা সংরক্ষণ না করলে পরে একই report আবার পাওয়া কঠিন। AEGIS এই তিনটি জায়গায় কাজ করে।""",
"The Idea in One Picture": """একটি রেস্তোরাঁর উদাহরণ দিয়ে ধারণাটি বোঝানো যায়। ওয়েটার খাবার ও পরিমাণ লিখে অর্ডার নেন, কিন্তু রান্না করেন না। এখানে মডেল ওয়েটারের মতো প্রশ্ন থেকে উদ্দেশ্য বোঝে, Intent Object অর্ডার ফর্মের মতো সেই তথ্য ধরে রাখে, আর compiler অনুমোদিত সংজ্ঞা দিয়ে query তৈরি করে। মডেল নিজে query লেখে না।""",
"Literature Review": """এই ক্ষেত্রের কাজগুলোর উদ্দেশ্য এক নয়। NaLIR প্রশ্ন বোঝার ওপর কাজ করে, nl4dv natural-language visualization specification তৈরি করে, আর RAT-SQL schema relation-aware encoding দিয়ে table ও column linking উন্নত করে। PICARD মডেলের তৈরি SQL সীমিত করে, G-SQL নিয়ম ও template ব্যবহার করে, এবং TriSQL SQL তৈরি ও পরিমার্জন করে। AEGIS-এ LLM উদ্দেশ্য বের করে, তারপর অনুমোদিত semantic layer ও deterministic compiler SQL তৈরি করে।""",
"Research Gap": """অনেক পদ্ধতি SQL তৈরির নির্ভুলতা বাড়ানোর দিকে মনোযোগ দেয়। তবে syntax সঠিক হলেই query নিরাপদ বা অর্থের দিক থেকে সঠিক হয় না। এই কাজে প্রাকৃতিক ভাষা বোঝার দায়িত্ব মডেলের কাছে রেখে SQL তৈরি করা হয়েছে স্পষ্ট semantic layer ও deterministic compiler দিয়ে।""",
"Objectives and Contributions": """গবেষণার মূল উদ্দেশ্য ভাষা বোঝা আর query তৈরিকে আলাদা করা। মডেল কোথায় থামবে আর application code কোথা থেকে শুরু করবে, সেটি ঠিক করাই প্রথম কাজ। সংজ্ঞাগুলো semantic layer-এ লেখা থাকায় যাচাই করা যায়। এরপর দুটি জিনিস মেপেছি: কতগুলো প্রশ্নের উত্তর দেয় ও কোনগুলোতে থামে, আর query-র অর্থ ও ফল ঠিক কি না। nopCommerce এখানে পরীক্ষার জায়গা, গবেষণার বিষয় নয়। Thesis-এ আরেকটি উদ্দেশ্য আছে: মডেল আর application-এর ধাপগুলোতে কত সময় লাগে।""",
"Research Methodology": """গবেষণায় Design Science Research পদ্ধতি অনুসরণ করেছি। সমস্যা চিহ্নিত করার পর artifact তৈরি, প্রদর্শন ও মূল্যায়ন করেছি এবং মূল্যায়নের ফল আবার ডিজাইনে ফিরিয়ে নিয়েছি। যেমন, row-by-row তুলনায় order-level যোগফল line item-এর join-এ বেড়ে যাওয়ার সমস্যা ধরা পড়ে, যা পরে compiler-এ সংশোধন করা হয়।""",
"The Semantic Layer: What AEGIS Is Allowed to Use": """পরের slide-গুলোতে বারবার “অনুমোদিত নাম” কথাটা আসবে, তাই আগে এই অংশটা বলছি। Semantic layer একটা অভিধান, যেটা মানুষ লেখে, model নয়। এতে তিন ধরনের জিনিস থাকে: কী মাপা যাবে, কীসের ভিত্তিতে ভাগ করা যাবে, আর কোন filter ও সময়ের নিয়ম চলবে। কোন table কার সঙ্গে যুক্ত, সেটাও এখানে ঘোষণা করা থাকে। যেমন, revenue কীভাবে গোনা হবে তা model ঠিক করে না, এই সংজ্ঞা ঠিক করে। যা এখানে নেই তা দিয়ে query তৈরি হয় না। নতুন system-এ বসাতে হলে এই অভিধান সেই system-এর জন্য নতুন করে লিখতে হবে।""",
"Step 5: The Report Is Saved with Its Definition": """শুরুতে তিন নম্বর সমস্যা বলেছিলাম: একবার ফল পেলেও তার সংজ্ঞা না থাকলে পরে report-টা আর কাজে লাগে না। এই ধাপ তার উত্তর। যাচাই করা request থেকে একটা identifier তৈরি হয়। একই request আবার এলে একই identifier হয়, তাই দ্বিতীয় copy না বানিয়ে আগের entry-টাই হালনাগাদ হয়। সংখ্যার সঙ্গে সংজ্ঞা, SQL আর দেখানোর ধরনও থাকে। Prototype-এ এগুলো একটা local file-এ থাকে; নিজে থেকে নিয়মিত refresh হওয়া বা আলাদা user-এর অনুমতি আমরা পরীক্ষা করিনি।""",
"How the Compiler Works for Any Question": """এতক্ষণ একটা প্রশ্ন ধরে দেখিয়েছি। এই slide-এ দেখাচ্ছি পদ্ধতিটা সব প্রশ্নে একই। এক, task class দেখে একটা নির্দিষ্ট template বাছা হয়। দুই, প্রতিটি অনুমোদিত নামের জায়গায় তার SQL expression বসে। তিন, কোন table কার সঙ্গে যুক্ত তার একটা মানচিত্র আগে থেকেই ঘোষণা করা আছে; program সেখানে সবচেয়ে ছোট পথ খোঁজে। চার, বাধ্যতামূলক শর্ত যোগ হয়, user-এর দেওয়া মান আলাদা করে পাঠানো হয়, আর নিষিদ্ধ শব্দ থাকলে query থেমে যায়। নিচে manufacturer-এর প্রশ্নে সবুজ পথটা বদলেছে, কিন্তু ধাপগুলো বদলায়নি। মানচিত্রে সব table দেখানো হয়নি, শুধু একটা অংশ।""",
"The Intent Object, and What It Selects": """Intent Object-এ SQL-এর কোনো field নেই। এতে প্রশ্নের উদ্দেশ্য ও নির্বাচিত ধারণাগুলো প্রকাশ করা হয়, আর confidence অনুপস্থিত থাকলে তার ডিফল্ট LOW। intent_class অনুযায়ী এগারোটি নির্দিষ্ট compiler path-এর একটি বেছে নেওয়া হয়। Semantic layer-এ অচেনা identifier SQL তৈরির আগেই প্রত্যাখ্যাত হয়।""",
"Semantic Mapping Under the Hood": """মডেল avg_order_value নির্বাচন করলে তার পেছনের SQL expression, AVG(COALESCE(o.OrderTotal, 0)), আসে প্রশাসকের নির্ধারিত সংজ্ঞা থেকে। একইভাবে প্রযোজ্য সংজ্ঞায় o.Deleted = 0-এর মতো শর্ত থাকে। Intent Object-এ মডেলের বোঝা উদ্দেশ্য থাকে, আর Analysis Plan-এ থাকে AEGIS অনুমোদিত সংজ্ঞার সঙ্গে যা মেলাতে পেরেছে।""",
"Template-Based SQL Compilation": """Compiler আগে থেকে নির্ধারিত query template ব্যবহার করে। Semantic layer-এর অনুমোদিত expression দিয়ে template পূরণ হয় এবং ফল হিসেবে read-only SELECT তৈরি হয়। ব্যবহারকারীর দেওয়া মান query-র কাঠামোয় জুড়ে না দিয়ে parameter হিসেবে ব্যবহার করা হয়।""",
"Walkthrough: A Question That Needs Four Joins": """এই উদাহরণে প্রশ্নের উত্তর দিতে চারটি join দরকার। মডেল প্রয়োজনীয় ধারণাগুলো নির্বাচন করে, কিন্তু join path দেয় না। ঘোষিত join graph থেকে BFS সেই পথ খুঁজে বের করে। Stock কম দশের প্রশ্নে সংখ্যাটি bound parameter হিসেবে ব্যবহৃত হয়। আর Google Ads থেকে revenue জানতে চাইলে traffic_source মডেল করা না থাকায় সিস্টেম কাছাকাছি কোনো মান ধরে নেয় না।""",
"Backup: Output Generation": """ফলাফলের আকৃতি অনুযায়ী আউটপুটের ধরন নির্ধারিত হয়। একটি সংখ্যা KPI হিসেবে, সারিগুলো টেবিল হিসেবে এবং সময়ভিত্তিক ফল চার্টে দেখানো যায়। Prototype উত্তরটির পাশাপাশি তা কোন পথে তৈরি হয়েছে, সেটিও দেখায়।""",
"Prototype Used to Test AEGIS": """এই prototype AEGIS-এর নকশা পরীক্ষা করার জন্য বানানো; এটি নিজে গবেষণার অবদান নয়। এতে FastAPI, MySQL, একটি OpenAI-compatible API এবং semantic-layer ফাইল ব্যবহার করেছি। Seed data-তে ২,৫০০টি order, ৬,৩২০টি order item, ১,২০০ জন customer এবং ১৭টি product আছে। ছোট product catalogue মূল্যায়নের একটি সীমা, বিশেষ করে bestseller ধরনের প্রতিবেদনের ক্ষেত্রে।""",
"Evaluation Track 1: 500 Natural-Language Questions": """এটি live end-to-end run: ৫০০টি প্রশ্নই live মডেল দিয়ে চালানো। ৫০০টিতেই মডেল ব্যবহারযোগ্য ফর্ম দিয়েছে। উত্তর দেওয়ার কথা এমন ৪২৫টির মধ্যে ৪২১টির SQL তৈরি হয়েছে এবং ৪২১টিই চলেছে। বাকি চারটির দুটিতে refund-এর অর্থ অস্পষ্ট ছিল, আর দুটি low stock প্রশ্নে মডেল ভুল ঘর পূরণ করেছিল। ৪২৫টির মধ্যে ৩৮৬টিতে intent হুবহু প্রত্যাশিত উত্তরের সমান। হুবহু না মিললেও SQL-এর অর্থ ঠিক থাকতে পারে, সাতটি ক্ষেত্রে তাই হয়েছে।
প্রধান মাপ Gold SQL semantic alignment: ৪২১টি SQL-এর অর্থ আলাদা করে লেখা reference SQL-এর সঙ্গে মেলানো। ৩৯১টি মিলেছে, ৩০টি মেলেনি। বেশির ভাগ অমিল row limit-এ: AEGIS দিয়েছে ১০০, reference-এ ছিল ১০। এই পর্যালোচনা আমি নিজে করেছি; এটি SQL-এর অর্থের তুলনা, ফেরত আসা মানের নয়। সীমার বাইরের ৭৫টির একটিরও উত্তর দেয়নি।""",
"Where the Time Goes": """সময়ের বড় অংশ মডেলের মাধ্যমে intent পাওয়ার পেছনে ব্যয় হয়, আর অন্যান্য ধাপে অপেক্ষাকৃত কম সময় লাগে। মডেলের response time নির্দিষ্ট gateway ও provider-এর ওপর নির্ভর করে, তাই অন্য deployment-এ তা ভিন্ন হতে পারে। সংরক্ষিত widget refresh করতে মডেলকে আবার ডাকতে হয় না।""",

"Evaluation Track 2: 20 Reference Reports": """দ্বিতীয় মূল্যায়নে একই database-এ ২০টি report-এর ফল reference query-র সঙ্গে মেলানো হয়েছে। ১৯টির SQL তৈরি হয়েছে, ১৫টির ফল পুরো মিলেছে। বাকি পাঁচটির মধ্যে দুটিতে সারির সংখ্যা আলাদা, দুটিতে customer-এর নামের বদলে reference-এ email ছিল, আর low stock report-এর SQL তৈরি হয়নি। Reference-গুলো যেখানে সম্ভব nopCommerce 5.00.0-এর নিয়ম থেকে নেওয়া; কয়েকটির সংজ্ঞা এই গবেষণার জন্য ঠিক করা। আমাদের উদাহরণের category report মিলে যাওয়া ১৫টির একটি।""",
"Beneficiaries and Expected Impact": """ব্যবসায়িক ব্যবহারকারীরা প্রাকৃতিক ভাষায় প্রশ্ন করার সুযোগ পান এবং ডেভেলপারের বারবার নির্দিষ্ট রিপোর্ট তৈরির প্রয়োজন কমতে পারে। DBA অনুমোদিত metric, dimension ও join-এর সংজ্ঞা পর্যালোচনা করতে পারেন। গবেষণার দিক থেকে কাজটি ভাষা বোঝা ও query তৈরির কর্তৃত্ব আলাদা করার একটি পদ্ধতি দেখায়।""",
"Scope of the Evaluation": """এই prototype nopCommerce ও MySQL-এ মূল্যায়ন করা হয়েছে। Semantic layer সীমিত এবং প্রতিটি deployment-এর জন্য নির্ধারিত। Spider ও BIRD-এর মতো benchmark অপরিচিত schema-তে generalisation মাপে, যা এই deployment-specific মূল্যায়নের লক্ষ্য নয়। Gateway প্রতিটি request-এ model alias resolve করে এবং ফলাফলের প্রতিটি সারিতে কোন মডেল সাড়া দিয়েছে তা সংরক্ষিত থাকে। গবেষণার পরিধি single-request analytics।""",
"Limitations I Would Raise First": """Live end-to-end run-এ generated ৪২১টি SQL gold reference SQL-এর সঙ্গে static semantic alignment audit করা হয়েছে; এটি result-set verification বা external annotation নয়। ছোট catalogue-এ ১৭টি product থাকায় bestseller-এর মতো রিপোর্টের মূল্যায়ন সীমিত। কিছু supported প্রশ্ন intent-এর অস্পষ্টতা বা ভুল slot নির্বাচনের কারণে SQL তৈরি করতে পারেনি। অন্য SQL dialect সমর্থন করতে compiler বাড়াতে হবে। ২০-report differential evidence একটি পৃথক, database-result fidelity track।""",
"Conclusion": """Slide-এর point-গুলোর মূল কথা তিনটি। এক, মডেল শুধু প্রশ্ন বোঝে; SQL লেখার দায়িত্ব তার নয়। দুই, query-তে কী থাকতে পারে তা ঠিক করে আমাদের অনুমোদিত সংজ্ঞা: metric, dimension, join, filter আর সময়ের নিয়ম। প্রশ্ন অস্পষ্ট বা সীমার বাইরে হলে সিস্টেম জিজ্ঞেস করে বা না বলে। তিন, query চলা আর query-র অর্থ ঠিক হওয়া এক কথা নয়, তাই দুটো আলাদা করে মেপেছি। তিনটি সংখ্যা তিনটি আলাদা প্রশ্নের উত্তর; এগুলো মিলিয়ে একটি accuracy বলা ঠিক হবে না। AEGIS যেকোনো প্রশ্নের জন্য text-to-SQL নয়; এটি অনুমোদিত সংজ্ঞার ভেতরে নিয়ন্ত্রিত reporting। পরীক্ষা হয়েছে একটি nopCommerce-ধরনের MySQL database-এ।""",
"Future Work": """পরবর্তী কাজের একটি লক্ষ্য হলো semantic layer বদলে অন্য একটি ই-কমার্স সিস্টেমে পদ্ধতিটি পরীক্ষা করা। আরও reference রিপোর্ট যোগ করা, PostgreSQL ও SQL Server-এর জন্য compiler বাড়ানো, অস্পষ্ট প্রশ্নে clarification উন্নত করা এবং deterministic SQL generation বজায় রেখে chart recommendation সমৃদ্ধ করাও সম্ভাব্য কাজ।""",
"References": """এই উপস্থাপনায় ব্যবহৃত গবেষণা ও প্রযুক্তিগত উৎসগুলো এখানে দেওয়া হয়েছে।""",
"Thank You & Discussion": """মনোযোগ দিয়ে শোনার জন্য ধন্যবাদ। এখন আপনাদের প্রশ্ন ও আলোচনার জন্য প্রস্তুত আছি।""",
"Current Limitations and Boundaries": """এই গবেষণার সীমা পাঁচটি জায়গায়। একটি মাত্র nopCommerce-ধরনের MySQL database-এ পরীক্ষা হয়েছে। Semantic layer-এ যা লেখা নেই, তার উত্তর দেওয়া যায় না। Compiler নিয়ম মেনে চলে, কিন্তু প্রথম ধাপে মডেল প্রশ্ন ভুল বুঝতে পারে। ফলের মান মেলানো হয়েছে ২০টি report-এ; ৪২১টি SQL-এর পর্যালোচনা আমি নিজে করেছি। Role অনুযায়ী access নকশায় আছে, মূল্যায়ন করা হয়নি।""",
"Proposed AEGIS Architecture: One Question, Seven Stages": """এখান থেকে একটি প্রশ্নই শেষ পর্যন্ত অনুসরণ করব: "Show product revenue by category"। প্রথম ধাপে মডেল শুধু প্রশ্নটি পড়ে একটি ফর্ম পূরণ করে। দ্বিতীয় থেকে সপ্তম ধাপ আমার লেখা application code। সেখানে মডেলকে আর ডাকা হয় না। কোনো তথ্য অস্পষ্ট হলে সিস্টেম পাল্টা প্রশ্ন করে, আর তালিকার বাইরে হলে না বলে দেয়। Permission Rewriter ধাপটি নকশার অংশ; prototype একটি নির্দিষ্ট public role ব্যবহার করে, তাই user-ভিত্তিক access মূল্যায়ন করা হয়নি।""",
"Step 1: The Model Fills a Form": """প্রশ্নের সঙ্গে মডেলকে অনুমোদিত measure ও grouping-এর একটি তালিকা দেওয়া হয়। মডেল সেখান থেকে নাম বেছে এই ফর্মটি ফেরত দেয়। একেই আমরা Intent Object বলি। বাঁ দিকের কলামটি ফর্মের ঘর, মাঝেরটি মডেলের আসল উত্তর। এটি ১১ ডিসেম্বরের live run-এর NQ257 নম্বর প্রশ্নের রেকর্ড। লক্ষ্য করুন, এখানে কোনো SQL বা join নেই। মডেল ভুল ঘর পূরণ করতে পারে; সেই সীমাবদ্ধতা পরে বলব।""",
"Step 2: Every Name Is Checked and Given Its Meaning": """এবার application code ফর্মের প্রতিটি নাম semantic layer-এর সঙ্গে মেলায়। Semantic layer হলো আমাদের লেখা একটি অভিধান: কোন নামের ব্যবসায়িক অর্থ কী আর database-এ সেটি কীভাবে হিসাব হয়। Product revenue মানে order total নয়, প্রতিটি item-এর কর-পূর্ব মূল্যের যোগফল। কারণ এক order-এ কয়েকটি category-র পণ্য থাকতে পারে; order total নিলে একই টাকা বারবার গোনা হতো। সব নাম মিললে ANSWER, অস্পষ্ট হলে CLARIFY, তালিকার বাইরে হলে REJECT।""",
"Step 3: The Compiler Assembles the SQL": """এটাই মূল ধাপ। বাঁ দিকে চূড়ান্ত SQL, ডান দিকে প্রতিটি অংশ কোথা থেকে এলো। SELECT-এর দুটি অংশ আগের slide-এর অভিধান থেকে। টেবিলগুলোর সংযোগ আসে আগে থেকে ঘোষণা করা join path থেকে; program graph search দিয়ে পথটি খুঁজে নেয়। WHERE-এর শর্তগুলো টেবিল ব্যবহার হলেই নিজে থেকে যোগ হয়। শেষ অংশ আসে segment template থেকে, আর ১০০ হলো default সীমা। একই Intent Object দিলে প্রতিবার একই SQL তৈরি হয়। এখানে মডেলের লেখা একটি শব্দও নেই।""",
"Step 4: The SQL Is Checked, Run and Shown": """SQL তৈরি হওয়ার পরও সরাসরি চালানো হয় না। আগে INSERT, UPDATE, DELETE, DROP-এর মতো নিষিদ্ধ শব্দ আছে কি না দেখা হয়। তারপর MySQL-এ চলে এবং ৭টি category-র ৭টি সারি ফেরে। একই SQL আমাদের ২০টি report তুলনার "Sales by category" report-এ reference query-র সঙ্গে পুরো মিলেছে। Chart-এর সংখ্যা database থেকে এসেছে, মডেল থেকে নয়। Data synthetic, তাই টাকার অঙ্ক বাস্তব দোকানের নয়।""",
"When AEGIS Does Not Answer": """ভালো সিস্টেম কখন উত্তর দেবে না, সেটাও জানে। দুটি উদাহরণই নিচের ৭৫টি প্রশ্নের মধ্য থেকে নেওয়া। প্রথমটিতে DHL আর FedEx-এর shipping cost তুলনা করতে বলা হয়েছে, delivered order প্রতি। মোট shipping cost আমাদের সংজ্ঞায় আছে, কিন্তু order প্রতি খরচের সংজ্ঞা নেই; তাই সিস্টেম জানতে চায় কোন হিসাবটি চাওয়া হচ্ছে। দ্বিতীয়টিতে supplier আমাদের সংজ্ঞায় নেই; তাই কাছাকাছি কোনো উত্তর বানিয়ে না দিয়ে না বলেছে। দুই ক্ষেত্রেই SQL তৈরি হয়নি। ৭৫টি প্রশ্নের একটিরও উত্তর দেয়নি: ৬৪টি বাতিল, ১১টিতে পাল্টা প্রশ্ন। Test-এ এই ৭৫টিরই প্রত্যাশিত ফল ছিল উত্তর না দেওয়া; বাতিল আর পাল্টা প্রশ্ন, দুটোকেই ঠিক ধরা হয়েছে।""",
"Backup: How a Filter Value Is Handled": """কেউ যদি জিজ্ঞেস করেন ব্যবহারকারীর দেওয়া মান SQL-এ ঢুকে যায় কি না, এই slide দেখাব। ১০০০ সংখ্যাটি SQL-এর লেখার মধ্যে নেই, সেখানে @p0 নামে একটি ফাঁকা জায়গা আছে। মানটি আলাদা parameter হিসেবে database-এ যায়। এটি live run-এর NQ319 নম্বর প্রশ্ন; ১৬টি সারি ফিরেছিল।""",
"Backup: Business Rules in Detail": """এই slide-এ আর Intent Object বা SQL দেখাচ্ছি না। প্রশ্ন বোঝার পরে compiler কীভাবে business meaning ঠিক রাখে, সেটিই মূল কথা। প্রথম rule হলো metric যে level-এর data মাপে—order, item, customer, বা product—breakdown-টিও সেই level-এর metric দিয়ে করতে হবে; না হলে একটি total অনেক row-তে repeat হতে পারে। অন্য দুইটি উদাহরণে deleted record বাদ দেওয়া এবং সঠিক date ও customer identity ব্যবহার করা দেখানো হয়েছে। এগুলো model-এর অনুমান নয়; semantic layer-এ আগেই লেখা rule।""",
"Backup: Proposed AEGIS Architecture": """AEGIS-এর সাতটি ধাপের প্রথমটিতে মডেল প্রশ্ন থেকে structured intent বের করে। পরবর্তী ধাপগুলো deterministic কোড দিয়ে সেই intent যাচাই করে, অনুমোদিত সংজ্ঞার সঙ্গে মেলায় এবং ফল তৈরি করে। মডেলের পাঠানো intent কোনো executable query নয়।""",
"Backup: Intent Extraction Boundary": """ব্যবহারকারীর প্রশ্নের সঙ্গে semantic layer থেকে তৈরি অনুমোদিত শব্দভাণ্ডার মডেলকে দেওয়া হয়। মডেল তার উত্তর structured JSON হিসেবে ফেরত দেয়। সেই intent-এ অনুমোদিত ধারণাগুলোর পরিচয় থাকে, কিন্তু SQL তৈরি বা join নির্ধারণের দায়িত্ব থাকে না।""",
"Backup: How the Intent Becomes SQL": """এখানে category অনুযায়ী product revenue বের করার প্রক্রিয়া দেখানো হয়েছে। মডেল একটি typed intent দেয়, যেখানে metric ও dimension-এর পরিচয় থাকে। Compiler intent class অনুযায়ী নির্দিষ্ট template বেছে নিয়ে semantic layer থেকে অনুমোদিত SQL expression খুঁজে নেয় এবং নির্ধারিত graph থেকে join path বের করে। Filter-এর মান parameter হিসেবে যুক্ত হয় এবং নিষিদ্ধ pattern পরীক্ষা করা হয়। এই ধাপে মডেলকে আর ডাকা হয় না।""",
"Backup: Conclusion in Full": """Slide-এর point-গুলোর মূল কথা তিনটি। এক, মডেল শুধু প্রশ্ন বোঝে; SQL লেখার দায়িত্ব তার নয়। দুই, query-তে কী থাকতে পারে তা ঠিক করে আমাদের অনুমোদিত সংজ্ঞা: metric, dimension, join, filter আর সময়ের নিয়ম। প্রশ্ন অস্পষ্ট বা সীমার বাইরে হলে সিস্টেম জিজ্ঞেস করে বা না বলে। তিন, query চলা আর query-র অর্থ ঠিক হওয়া এক কথা নয়, তাই দুটো আলাদা করে মেপেছি। তিনটি সংখ্যা তিনটি আলাদা প্রশ্নের উত্তর; এগুলো মিলিয়ে একটি accuracy বলা ঠিক হবে না। AEGIS যেকোনো প্রশ্নের জন্য text-to-SQL নয়; এটি অনুমোদিত সংজ্ঞার ভেতরে নিয়ন্ত্রিত reporting। পরীক্ষা হয়েছে একটি nopCommerce-ধরনের MySQL database-এ।""",
}


def _split_label(content):
    """Split 'Label: description' into a bold lead-in and a normal remainder.
    Returns (label_incl_colon, rest_incl_leading_space) or (None, content) if no label pattern exists."""
    if content.endswith(':'):
        return content, ''
    if ': ' in content:
        label, rest = content.split(': ', 1)
        return label + ':', ' ' + rest
    return None, content


def _set_hanging_indent(paragraph, marL_inches, indent_inches):
    pPr = paragraph._p.get_or_add_pPr()
    pPr.set('marL', str(int(Inches(marL_inches))))
    pPr.set('indent', str(int(Inches(indent_inches))))


def add_fit_picture(slide, image_path, left, top, width, height):
    """Insert an image scaled to fit inside a fixed box without distortion."""
    from PIL import Image
    with Image.open(image_path) as img:
        img_w, img_h = img.size
    box_w = int(width)
    box_h = int(height)
    scale = min(box_w / img_w, box_h / img_h)
    final_w = int(img_w * scale)
    final_h = int(img_h * scale)
    final_left = int(left + (box_w - final_w) / 2)
    final_top = int(top + (box_h - final_h) / 2)
    return slide.shapes.add_picture(image_path, final_left, final_top, final_w, final_h)


# --------------------------------------------------------------------------
# Text measurement. PowerPoint only recomputes its own "shrink text on
# overflow" autofit when a human opens and edits the shape, so a generated
# deck silently spills body text under the footer band. We therefore measure
# the wrapped text ourselves and pick a font size that actually fits.
#
# Pillow ships as a python-pptx dependency, so it is always importable. The
# Linux Liberation fonts are metric-compatible with the Windows fonts the
# template uses, which keeps the measurement valid on either platform.
# --------------------------------------------------------------------------
_FONT_FILES = {
    ('serif', False, False): [r'C:\Windows\Fonts\times.ttf',
                              '/usr/share/fonts/truetype/msttcorefonts/times.ttf',
                              '/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf'],
    ('serif', True, False): [r'C:\Windows\Fonts\timesbd.ttf',
                             '/usr/share/fonts/truetype/msttcorefonts/timesbd.ttf',
                             '/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf'],
    ('serif', False, True): [r'C:\Windows\Fonts\timesi.ttf',
                             '/usr/share/fonts/truetype/msttcorefonts/timesi.ttf',
                             '/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf'],
    ('serif', True, True): [r'C:\Windows\Fonts\timesbi.ttf',
                            '/usr/share/fonts/truetype/msttcorefonts/timesbi.ttf',
                            '/usr/share/fonts/truetype/liberation/LiberationSerif-BoldItalic.ttf'],
    ('mono', False, False): [r'C:\Windows\Fonts\consola.ttf',
                             '/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf'],
}
_font_cache = {}

# Collected at build time and reported at the end so a slide can never quietly
# ship with text running under the footer band.
OVERFLOW_WARNINGS = []

# The template's footer band starts here; no content shape may reach into it.
FOOTER_BAND_TOP_INCHES = 6.95

# The template's header band ("Rectangle 2" on the branding slide) runs from the
# top of the slide to 1.64", with a divider rule just under it. The band is not
# decorative padding: the source template starts its own body content at 2.37".
# Content placed above the band's lower edge is drawn *through* by the divider,
# which is what happened on 21 of the 31 slides before this guard existed.
HEADER_BAND_BOTTOM_INCHES = 1.64
CONTENT_TOP_INCHES = HEADER_BAND_BOTTOM_INCHES + 0.08

# The footer band's own rectangle starts at 6.88"; the placeholders inside it
# start at 6.95". Content has to clear the rectangle, not the placeholders.
FOOTER_BAND_RECT_TOP_INCHES = 6.88
CONTENT_BOTTOM_INCHES = FOOTER_BAND_RECT_TOP_INCHES - 0.06

# Bottom-anchored callouts keep their position when a slide's stack is moved
# down, so the stack is compressed into the space above them instead.
ANCHORED_PREFIXES = ("In plain terms:",)

# Projector legibility floors. A thesis is presented in a room, not read on a
# laptop: text that autofit or a hand-set size drove below these was legible in
# the file and not from the back row. Anything that cannot meet them needs less
# content, not a smaller size, so the build reports what it had to raise.
MIN_BODY_PT = 14.0
MIN_TABLE_PT = 12.0
MIN_CODE_PT = 10.0
MIN_LABEL_PT = 12.0

BAND_ADJUSTMENTS = []


def _load_font(family, bold, italic, size_pt):
    """Return a PIL font for measurement, or None if no usable font file exists."""
    key = (family, bold, italic, round(size_pt, 1))
    if key in _font_cache:
        return _font_cache[key]
    from PIL import ImageFont
    font = None
    for path in _FONT_FILES.get((family, bold, italic), []):
        if os.path.exists(path):
            # PIL sizes in pixels; at 72 dpi one point is one pixel, so points
            # and pixels coincide and the returned widths are already in points.
            font = ImageFont.truetype(path, max(int(round(size_pt)), 1))
            break
    _font_cache[key] = font
    return font


def _text_width_pt(text, family, bold, italic, size_pt):
    font = _load_font(family, bold, italic, size_pt)
    if font is not None:
        return font.getlength(text)
    # Conservative fallback if no font file is available on this machine.
    return len(text) * size_pt * (0.55 if bold else 0.50)


def _wrapped_line_count(runs, first_line_width_pt, body_width_pt):
    """Greedy word wrap across a paragraph's runs; returns the number of lines."""
    words = []  # (text, family, bold, italic, size)
    for text, family, bold, italic, size in runs:
        parts = text.split(' ')
        for i, part in enumerate(parts):
            if part == '' and i > 0:
                continue
            words.append((part, family, bold, italic, size))
    if not words:
        return 1

    lines = 1
    limit = first_line_width_pt
    used = 0.0
    for i, (word, family, bold, italic, size) in enumerate(words):
        piece = word if used == 0 else ' ' + word
        w = _text_width_pt(piece, family, bold, italic, size)
        if used > 0 and used + w > limit:
            lines += 1
            limit = body_width_pt
            used = _text_width_pt(word, family, bold, italic, size)
        else:
            used += w
    return lines


def _build_paragraph_plan(text, font_size, header_color):
    """Parse the structured text block into per-paragraph render instructions.

    Kept separate from rendering so the same plan can be measured at several
    candidate font sizes before anything is written into the slide.
    """
    plan = []
    for raw in text.split('\n'):
        stripped = raw.strip()
        if not stripped:
            continue

        leading_spaces = len(raw) - len(raw.lstrip(' '))
        is_indented = leading_spaces >= 1
        is_bullet = stripped.startswith('- ') and not is_indented
        is_dash_bullet = stripped.startswith('- ') and not is_indented
        is_numbered = bool(re.match(r'^\d+\.\s', stripped)) and not is_indented
        is_sql_line = bool(re.match(r'^(SELECT|FROM|WHERE|GROUP BY|ORDER BY|LIMIT|LEFT JOIN|JOIN|AND)\b', stripped))
        is_code = stripped in ('{', '}') or (is_indented and (stripped.startswith('"') or is_sql_line))

        if is_code:
            plan.append(dict(
                runs=[(stripped, 'Consolas', 'mono', False, False,
                       max(font_size - 3, 11), CODE_COLOR)],
                marL=0.4, indent=0.0, space_before=0, space_after=0, wrap=False))
            continue

        if is_bullet or is_dash_bullet or is_numbered:
            if is_bullet:
                content = stripped[2:].strip()
            elif is_dash_bullet:
                content = stripped[2:].strip()
            else:
                content = stripped
            label, rest = _split_label(content)
            if is_bullet:
                marker = '- '
            elif is_dash_bullet:
                marker = '- '
            else:
                marker = ''
            if label is not None:
                runs = [(marker + label, TEMPLATE_FONT, 'serif', True, False,
                         font_size, header_color)]
                if rest:
                    runs.append((rest, TEMPLATE_FONT, 'serif', False, False,
                                 font_size, BODY_COLOR))
            else:
                runs = [(marker + content, TEMPLATE_FONT, 'serif', False, False,
                         font_size, BODY_COLOR)]
            plan.append(dict(runs=runs, marL=0.28, indent=-0.28,
                             space_before=3, space_after=7, wrap=True))
            continue

        if is_indented:
            plan.append(dict(
                runs=[(stripped, TEMPLATE_FONT, 'serif', False, True,
                       max(font_size - 2, 12), SUBDETAIL_COLOR)],
                marL=0.5, indent=0.0, space_before=0, space_after=8, wrap=True))
            continue

        # Section header / framing statement. A bare "Heading:" gets the full
        # bold treatment; a "Label: narrative sentence" gets a bold lead-in
        # plus a normal-weight continuation so it doesn't read as a wall of bold text.
        label, rest = _split_label(stripped)
        if label is not None:
            runs = [(label, TEMPLATE_FONT, 'serif', True, False,
                     font_size + (3 if not rest else 1), header_color)]
            if rest:
                runs.append((rest, TEMPLATE_FONT, 'serif', False, False,
                             font_size, BODY_COLOR))
        else:
            runs = [(stripped, TEMPLATE_FONT, 'serif', True, False,
                     font_size + 3, header_color)]
        plan.append(dict(runs=runs, marL=0.0, indent=0.0,
                         space_before=12, space_after=5, wrap=True))

    return plan


def _plan_height_pt(plan, width_inches, line_spacing=1.08):
    """Estimated rendered height of a paragraph plan, in points."""
    total = 0.0
    for i, para in enumerate(plan):
        max_size = max(r[5] for r in para['runs'])
        if para['wrap']:
            body_w = (width_inches - para['marL']) * 72.0
            first_w = (width_inches - para['marL'] - para['indent']) * 72.0
            measure_runs = [(r[0], r[2], r[3], r[4], r[5]) for r in para['runs']]
            lines = _wrapped_line_count(measure_runs, first_w, body_w)
        else:
            lines = 1
        # PowerPoint's single-spaced line box is ~1.2x the point size.
        total += lines * max_size * 1.2 * line_spacing
        total += para['space_after']
        if i > 0:
            total += para['space_before']
    return total


def _is_content_shape(shape):
    """True for a shape that carries slide content rather than template chrome.

    Chrome is positional: the title, logo and header band sit above 1.0", and
    the footer band and its placeholders sit at 6.85" and below. The title
    slide's own bands sit at different heights, so a full-bleed rectangle with
    no text is treated as chrome wherever it appears.
    """
    top = shape.top / 914400.0
    height = shape.height / 914400.0
    width = shape.width / 914400.0
    if width >= 13.0 and not (shape.has_text_frame and shape.text_frame.text.strip()):
        return False
    return (height > 0.05 or shape.shape_type == MSO_SHAPE_TYPE.LINE) and 1.0 <= top < 6.85


def _is_anchored(shape):
    if not shape.has_text_frame:
        return False
    return shape.text_frame.text.strip().startswith(ANCHORED_PREFIXES)


def enforce_content_band(slide, slide_number):
    """Move a slide's content stack out of the header band.

    The whole stack moves together, because the shapes on these slides are
    positioned relative to one another: dropping only the topmost shape would
    push it into the one below. When the shifted stack no longer fits above the
    footer (or above a bottom-anchored callout), it is scaled into the space
    that is available, which preserves the relative layout instead of letting
    one element collide with the next.
    """
    content = [sh for sh in slide.shapes if _is_content_shape(sh)]
    movable = [sh for sh in content if not _is_anchored(sh)]
    if not movable:
        return

    old_min = min(sh.top for sh in movable) / 914400.0
    shift = CONTENT_TOP_INCHES - old_min
    if shift <= 0.001:
        return

    anchored_tops = [sh.top / 914400.0 for sh in content if _is_anchored(sh)]
    limit = (min(anchored_tops) - 0.08) if anchored_tops else CONTENT_BOTTOM_INCHES

    old_max = max((sh.top + sh.height) for sh in movable) / 914400.0
    span = old_max - old_min
    available = limit - CONTENT_TOP_INCHES
    scale = min(1.0, available / span) if span > 0.001 else 1.0

    for sh in movable:
        offset = (sh.top / 914400.0) - old_min
        sh.top = Inches(CONTENT_TOP_INCHES + offset * scale)
        if scale < 1.0:
            sh.height = int(sh.height * scale)

    BAND_ADJUSTMENTS.append(
        "slide %d: content began at %.2f\", moved down %.2f\"%s"
        % (slide_number, old_min, shift,
           "" if scale >= 1.0 else " and compressed to %.0f%% to clear the footer" % (scale * 100)))


def _effective_run(run, para):
    """Size and family actually rendered for a run.

    Most of this deck sets the font on the paragraph rather than the run, so a
    run whose own ``font.size`` is None is not 18pt — it inherits. Reading only
    the run made an earlier version of this check report every code block as
    overflowing, which is worse than not checking at all.
    """
    size = run.font.size or para.font.size
    size_pt = size.pt if size is not None else 18.0
    name = run.font.name or para.font.name or TEMPLATE_FONT
    family = 'mono' if name and 'consol' in name.lower() else 'serif'
    return size_pt, family


def _measure_shape_text_pt(shape):
    """Rendered height of the text already inside a shape, in points."""
    tf = shape.text_frame
    width_inches = shape.width / 914400.0 - 0.1
    wraps = tf.word_wrap is not False
    total = 0.0
    paragraphs = [p for p in tf.paragraphs if p.runs]
    for index, para in enumerate(paragraphs):
        runs = []
        for run in para.runs:
            size_pt, family = _effective_run(run, para)
            runs.append((run.text, family, bool(run.font.bold), bool(run.font.italic), size_pt))
        max_size = max(r[4] for r in runs)
        if wraps:
            marL = float(para._p.get_or_add_pPr().get('marL') or 0) / 914400.0
            body_w = max(12.0, (width_inches - marL) * 72.0)
            lines = _wrapped_line_count(runs, body_w, body_w)
        else:
            lines = 1
        spacing = para.line_spacing if isinstance(para.line_spacing, float) else 1.0
        total += lines * max_size * 1.2 * spacing
        if para.space_after is not None and index < len(paragraphs) - 1:
            total += para.space_after.pt
    return total


def verify_content_band(prs):
    """Re-measure every finished slide, after all geometry has been decided.

    The autofit inside ``add_bullet_text`` runs before the band guard resizes
    anything, so this is the check that the deck actually ships correct: it
    reads the shapes as they now stand and reports any that sit inside a band
    or whose text no longer fits the box it ended up with.
    """
    problems = []
    for i, slide in enumerate(prs.slides, 1):
        for sh in slide.shapes:
            if not _is_content_shape(sh):
                continue
            top = sh.top / 914400.0
            bottom = top + sh.height / 914400.0
            label = (sh.text_frame.text.strip()[:44].replace("\n", " ")
                     if sh.has_text_frame else "shape")
            if top < HEADER_BAND_BOTTOM_INCHES - 0.001:
                problems.append("slide %d: %r starts at %.2f\", inside the header band" % (i, label, top))
            if bottom > FOOTER_BAND_RECT_TOP_INCHES + 0.001:
                problems.append("slide %d: %r ends at %.2f\", inside the footer band" % (i, label, bottom))
            if sh.has_text_frame and sh.text_frame.text.strip():
                need = _measure_shape_text_pt(sh)
                have = (sh.height / 914400.0) * 72.0
                # The estimate approximates wrapping and uses a 1.2x line box,
                # so it carries a few per cent of error. Flagging at exactly the
                # box height would report rounding as breakage; the tolerance is
                # sized to catch a line that genuinely does not fit.
                if need > have * 1.06 + 2.0:
                    problems.append("slide %d: %r needs %.0fpt of height but has %.0fpt"
                                    % (i, label, need, have))
    return problems


def add_bullet_text(slide, text, left, top, width, height, font_size=18, header_color=None,
                    min_font_size=14, autofit=True, line_spacing=1.08):
    """Render a structured block of text with real typographic hierarchy:
    - lines ending in ':' or plain framing statements -> bold section headers
    - lines starting with '- ' or 'N. ' -> hanging-indent bullets, with an optional
      bold 'Label:' lead-in split from the rest of the sentence
    - indented lines -> italic sub-detail/description text
    - lines that are '{', '}', or indented quoted JSON fields -> small monospace code text

    When ``autofit`` is on, the requested ``font_size`` is the maximum: the text
    is measured and stepped down (never below ``min_font_size``) until it fits
    inside ``height``, so no slide can spill body text under the footer band.
    """
    if header_color is None:
        header_color = HEADER_COLOR

    width_inches = width / 914400
    available_pt = (height / 914400) * 72.0

    effective_size = font_size
    if autofit:
        candidate = font_size
        while candidate > min_font_size:
            plan = _build_paragraph_plan(text, candidate, header_color)
            if _plan_height_pt(plan, width_inches, line_spacing) <= available_pt:
                break
            candidate -= 0.5
        effective_size = max(candidate, min_font_size)

    plan = _build_paragraph_plan(text, effective_size, header_color)
    overflow = _plan_height_pt(plan, width_inches, line_spacing) - available_pt
    if autofit and overflow > 0:
        # Autofit bottomed out at min_font_size and the text still does not fit;
        # the slide needs trimming rather than a smaller font.
        OVERFLOW_WARNINGS.append(
            "%.0fpt of text overflows a %.2f\" box at the %spt floor: %r"
            % (overflow, height / 914400, min_font_size, text.strip()[:60]))

    txBox = slide.shapes.add_textbox(left, top, width, height)
    tf = txBox.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = 0
    tf.margin_top = 0
    tf.margin_right = 0

    for i, para in enumerate(plan):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.line_spacing = line_spacing
        for run_text, font_name, _family, bold, italic, size, color in para['runs']:
            run = p.add_run()
            run.text = run_text
            run.font.name = font_name
            run.font.bold = bold
            run.font.italic = italic
            run.font.size = Pt(size)
            run.font.color.rgb = color
        _set_hanging_indent(p, para['marL'], para['indent'])
        p.space_before = Pt(para['space_before'])
        p.space_after = Pt(para['space_after'])

    return txBox


def add_problem_statement_text(slide, left, top, width, height, font_size=16):
    """Render the Problem Statement slide without blue body-text headers."""
    lines = [
        ("Bringing natural language to operational reporting raises three problems:", True),
        ("1. Query Control", True),
        ("A model that writes SQL can refer to tables or relationships that do not exist, or ask for an operation that a reporting interface should not perform.", False),
        ("2. Meaning and Ambiguity", True),
        ("A query can run and still count the wrong records. “Show refunds” may mean how many orders were refunded, or how much money was returned.", False),
        ("3. Repeatable Reports", True),
        ("A result that is returned once, without its definition, is hard to use for recurring reporting.", False),
    ]
    txBox = slide.shapes.add_textbox(left, top, width, height)
    tf = txBox.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = 0
    tf.margin_top = 0
    tf.margin_right = 0

    for i, (text, bold) in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.line_spacing = 1.08
        p.space_before = Pt(8 if i in (1, 3, 5) else 0)
        p.space_after = Pt(5 if bold else 9)
        run = p.add_run()
        run.text = text
        run.font.name = TEMPLATE_FONT
        run.font.bold = bold
        run.font.italic = False
        run.font.size = Pt(font_size + (1 if i == 0 else 0))
        run.font.color.rgb = BODY_COLOR
    return txBox


def style_table(table, header_rows=1, zebra_color=RGBColor(0xF2, 0xF4, 0xF8),
                margin_left=0.1, margin_right=0.1, margin_top=0.05, margin_bottom=0.05):
    """Vertically center cell text, add breathing-room margins, and zebra-stripe body rows."""
    for r_idx, row in enumerate(table.rows):
        for cell in row.cells:
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(margin_left)
            cell.margin_right = Inches(margin_right)
            cell.margin_top = Inches(margin_top)
            cell.margin_bottom = Inches(margin_bottom)
            if r_idx >= header_rows and (r_idx - header_rows) % 2 == 1:
                cell.fill.solid()
                cell.fill.fore_color.rgb = zebra_color

def copy_paragraph_fonts_to_runs(prs):
    """Repeat paragraph-level font defaults on the runs that rely on them.

    Many helpers set the font on the paragraph only. Not every viewer applies
    those defaults, so the finished deck carries them on the runs as well.
    """
    ns = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
    order = ['ln', 'noFill', 'solidFill', 'latin', 'ea', 'cs', 'sym']
    for slide in prs.slides:
        for paragraph in slide._element.iter(ns + 'p'):
            defaults = paragraph.find(ns + 'pPr/' + ns + 'defRPr')
            if defaults is None:
                continue
            for run in paragraph.findall(ns + 'r'):
                props = run.find(ns + 'rPr')
                if props is None:
                    props = run.makeelement(ns + 'rPr', {})
                    run.insert(0, props)
                for key, value in defaults.attrib.items():
                    if key not in props.attrib:
                        props.set(key, value)
                present = {child.tag for child in props}
                children = list(props) + [copy.deepcopy(c) for c in defaults if c.tag not in present]
                for child in list(props):
                    props.remove(child)
                for child in sorted(children, key=lambda c: order.index(c.tag[len(ns):])):
                    props.append(child)


def export_pdf(pptx_path):
    """Write the PDF beside the deck with LibreOffice."""
    office = shutil.which('soffice') or shutil.which('libreoffice') or r'C:\Program Files\LibreOffice\program\soffice.exe'
    if not os.path.exists(office):
        raise SystemExit("LibreOffice was not found. Open the deck in PowerPoint and export the PDF from there.")
    subprocess.run([office, '--headless', '--convert-to', 'pdf', '--outdir', os.path.dirname(pptx_path), pptx_path],
                   check=True, timeout=180)


def create_presentation():
    """Build the final-defense deck using the university template style."""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    repo_root = os.path.dirname(os.path.dirname(script_dir))
    output_path = os.path.join(script_dir, 'Md_Riaz_Final_Defense_0322310105101024.pptx')
    figures_dir = os.path.join(script_dir, 'thesis_book_generator', 'figures')
    presentation_assets_dir = os.path.join(script_dir, 'presentation_assets')
    template_path = os.path.join(
        repo_root, 'other person thesis', 'Md.Mominur Rahaman spring2022 Batch 14th Id 0322210105101511.pptx')

    def load_result_json(filename):
        """Read a committed evaluation artifact, or return None if it is absent.

        The results slides render from these files rather than from figures
        typed into this script, so a re-run followed by a rebuild updates the
        deck automatically and the two cannot disagree. Returning None on a
        missing file matters as much as the happy path: the slide then prints
        "not measured" instead of leaving a previous run's number on screen,
        which is the failure this project keeps correcting elsewhere.
        """
        path = os.path.join(repo_root, 'evaluation_dataset', filename)
        try:
            with open(path, encoding='utf-8-sig') as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return None

    prs = pptx.Presentation(template_path)
    prs.core_properties.title = 'AEGIS: A Constraint-Based Architecture for Safe LLM-Assisted Natural Language Analytics'
    prs.core_properties.subject = 'Final Defense Presentation'
    prs.core_properties.author = 'Md. Riaz'
    orig_s1, orig_s2 = list(prs.slides)[:2]

    logo_blob_s1 = [s for s in orig_s1.shapes if s.name == 'Picture 9'][0].image.blob
    logo_blob_s2 = [s for s in orig_s2.shapes if s.name == 'Picture 9'][0].image.blob
    pic_s1 = [s for s in orig_s1.shapes if s.name == 'Picture 9'][0]
    pic_s2 = [s for s in orig_s2.shapes if s.name == 'Picture 9'][0]
    footer_placeholders = [sh for sh in orig_s2.shapes
                           if sh.name in ('Date Placeholder 3', 'Footer Placeholder 4', 'Slide Number Placeholder 5')]
    dept_textbox = [sh for sh in orig_s1.shapes if sh.name == 'TextBox 14'][0]
    # Shown in the footer of every content slide. Set this to the defense date
    # before the deck is presented — a stale date is the first thing a committee
    # notices, and it appears on all twenty-odd slides.
    footer_date = "Tuesday, December 29, 2026"

    for s in list(prs.slides._sldIdLst):
        prs.part.drop_rel(s.rId)
    prs.slides._sldIdLst.clear()

    primary_color = RGBColor(0, 51, 102)
    light_blue = RGBColor(0xE9, 0xF1, 0xFA)
    soft_green = RGBColor(0xE2, 0xF0, 0xD9)
    soft_amber, amber = RGBColor(0xFF, 0xF2, 0xCC), RGBColor(0xB8, 0x86, 0x0B)
    soft_red, dark_red = RGBColor(0xFB, 0xE3, 0xE0), RGBColor(0xB0, 0x3A, 0x2E)
    dark_green = RGBColor(0x3B, 0x7D, 0x3B)
    white = RGBColor(255, 255, 255)
    pale_border = RGBColor(0xC9, 0xD6, 0xE8)

    def apply_title_slide_branding(s):
        for sh in orig_s1.shapes:
            if sh.name in ['Rectangle 2', 'Rectangle 6']:
                s.shapes._spTree.insert(2, copy.deepcopy(sh._element))
        s.shapes.add_picture(io.BytesIO(logo_blob_s1), pic_s1.left, pic_s1.top, pic_s1.width, pic_s1.height)
        # Sits below both name columns and clear of the footer band, which on
        # this layout starts at 6.50". At 5.92" it was overlapped by the longer
        # left-hand column, whose six lines need more height than its box.
        dept = s.shapes.add_textbox(dept_textbox.left, Inches(5.78), dept_textbox.width, Inches(0.46))
        tf = dept.text_frame
        tf.word_wrap = True
        lines = [
            ("Department of Computer Science & Engineering", 15),
            ("Pundra University of Science & Technology, Bogura - 5800", 12),
        ]
        for i, (line_text, size) in enumerate(lines):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = line_text
            p.alignment = PP_ALIGN.CENTER
            p.font.name = TEMPLATE_FONT
            p.font.size = Pt(size)


    def apply_content_slide_branding(s, slide_number):
        for sh in orig_s2.shapes:
            if sh.name in ['Rectangle 2', 'Rectangle 6', 'Rectangle 10']:
                s.shapes._spTree.insert(2, copy.deepcopy(sh._element))
        s.shapes.add_picture(io.BytesIO(logo_blob_s2), pic_s2.left, pic_s2.top, pic_s2.width, pic_s2.height)
        for sh in footer_placeholders:
            s.shapes._spTree.append(copy.deepcopy(sh._element))
        for ph in s.placeholders:
            ph_type = str(ph.placeholder_format.type)
            if ph_type.startswith('DATE'):
                ph.text_frame.text = footer_date
            elif ph_type.startswith('FOOTER'):
                ph.text_frame.text = "Department of Computer Science & Engineering, PUB"
            elif ph_type.startswith('SLIDE_NUMBER'):
                ph.text_frame.text = str(slide_number)
            for p in ph.text_frame.paragraphs:
                p.font.name = TEMPLATE_FONT

    def add_title_slide(notes=""):
        s = prs.slides.add_slide(prs.slide_layouts[0])
        apply_title_slide_branding(s)
        eyebrow = s.shapes.add_textbox(Inches(1.6666), Inches(1.8285), Inches(10.0), Inches(0.4429))
        ep = eyebrow.text_frame.paragraphs[0]
        # No trailing "on": the date that used to follow it is not on this slide,
        # so the sentence was left dangling.
        ep.text = "Final Defense Presentation"
        ep.alignment = PP_ALIGN.CENTER
        ep.font.size = Pt(22)
        ep.font.name = TEMPLATE_FONT

        title_shape = s.placeholders[0]
        title_shape.left = Inches(1.6666)
        title_shape.top = Inches(2.55)
        title_shape.width = Inches(10.0)
        # Two lines at 31pt with 1.12 spacing need ~1.16"; 1.05" left the second
        # line sitting on the box edge.
        title_shape.height = Inches(1.20)
        title_shape.text = "AEGIS: A Constraint-Based Architecture for Safe\nLLM-Assisted Natural Language Analytics"
        for p in title_shape.text_frame.paragraphs:
            p.font.color.rgb = primary_color
            p.font.bold = True
            p.font.size = Pt(31)
            p.font.name = TEMPLATE_FONT
            p.alignment = PP_ALIGN.CENTER
            p.line_spacing = 1.12

        def add_label_value_block(label_text, value_lines, left_in, label_top_in, value_top_in, width_in):
            label_box = s.shapes.add_textbox(Inches(left_in), Inches(label_top_in), Inches(width_in), Inches(0.4))
            lp = label_box.text_frame.paragraphs[0]
            lp.text = label_text
            lp.font.size = Pt(16)
            lp.font.name = TEMPLATE_FONT
            lp.font.italic = True
            lp.alignment = PP_ALIGN.LEFT

            value_box = s.shapes.add_textbox(Inches(left_in), Inches(value_top_in), Inches(width_in), Inches(1.90))
            vtf = value_box.text_frame
            vtf.word_wrap = True
            for i, (line_text, size, bold) in enumerate(value_lines):
                p = vtf.paragraphs[0] if i == 0 else vtf.add_paragraph()
                p.text = line_text
                p.font.size = Pt(size)
                p.font.name = TEMPLATE_FONT
                p.font.bold = bold
                p.line_spacing = 1.05

        add_label_value_block(
            "Presented By", [
                ("Md. Riaz", 20, True),
                ("Program: B.Sc. in CSE (Diploma)", 14, False),
                ("ID: 0322310105101024", 14, False),
                ("Batch: 16th", 14, False),
                ("8th Semester / 4th Year", 14, False),
                ("Session: Spring - 2023", 14, False),
                ("Course Code: CSE 499(B)", 14, False),
            ], 1.67, 3.98, 4.34, 4.55)
        add_label_value_block(
            "Supervised By", [
                ("Mst. Sahela Rahman", 20, True),
                ("Lecturer", 14, False),
                ("Dept. of CSE, PUB", 14, False),
            ], 7.95, 3.98, 4.34, 4.25)
        if notes:
            s.notes_slide.notes_text_frame.text = notes
        return s

    content_slide_count = [1]

    def add_content_slide(title_text, notes=""):
        notes = notes or SPEAKER_NOTES.get(title_text, "")
        s = prs.slides.add_slide(prs.slide_layouts[5])
        content_slide_count[0] += 1
        apply_content_slide_branding(s, content_slide_count[0])
        if len(s.placeholders) > 0:
            title_shape = s.placeholders[0]
            title_shape.left = Inches(1.3)
            title_shape.top = Inches(0.4)
            title_shape.width = Inches(10.5)
            title_shape.height = Inches(0.8)
            title_shape.text = title_text
            for p in title_shape.text_frame.paragraphs:
                p.font.color.rgb = primary_color
                p.font.bold = True
                p.font.size = Pt(24)
                p.font.name = TEMPLATE_FONT
        if notes:
            s.notes_slide.notes_text_frame.text = notes
        return s

    def set_cell(cell, text, size=12, bold=False, color=BODY_COLOR, align=PP_ALIGN.LEFT, fill=None):
        size = max(size, MIN_TABLE_PT)
        cell.text = text
        cell.margin_left = Inches(0.06)
        cell.margin_right = Inches(0.06)
        cell.margin_top = Inches(0.03)
        cell.margin_bottom = Inches(0.03)
        if fill is not None:
            cell.fill.solid()
            cell.fill.fore_color.rgb = fill
        for p in cell.text_frame.paragraphs:
            p.font.name = TEMPLATE_FONT
            p.font.size = Pt(size)
            p.font.bold = bold
            p.font.color.rgb = color
            p.alignment = align
            p.line_spacing = 1.0

    def add_header_row(table, headers, size=12):
        size = max(size, MIN_TABLE_PT)
        for i, header in enumerate(headers):
            set_cell(table.cell(0, i), header, size=size, bold=True,
                     color=RGBColor(255, 255, 255), align=PP_ALIGN.CENTER, fill=primary_color)

    def add_flat_box(slide, text, left, top, width, height, fill, border=primary_color, font_size=15):
        font_size = max(font_size, MIN_LABEL_PT)
        shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill
        shape.line.color.rgb = border
        shape.line.width = Pt(1)
        tf = shape.text_frame
        tf.word_wrap = True
        tf.margin_left = Inches(0.12)
        tf.margin_right = Inches(0.12)
        tf.margin_top = Inches(0.06)
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.text = text
        p.font.name = TEMPLATE_FONT
        p.font.size = Pt(font_size)
        p.font.bold = True
        p.font.color.rgb = primary_color
        p.alignment = PP_ALIGN.CENTER
        return shape

    def add_sql_box(slide, sql, left, top, width, height, font_size=11):
        font_size = max(font_size, MIN_CODE_PT)
        box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, height)
        box.fill.solid()
        box.fill.fore_color.rgb = RGBColor(0xF7, 0xF7, 0xF7)
        box.line.color.rgb = RGBColor(0xB7, 0xB7, 0xB7)
        tf = box.text_frame
        tf.word_wrap = True
        tf.margin_left = Inches(0.04)
        tf.margin_right = Inches(0.1)
        tf.margin_top = Inches(0.08)
        tf.vertical_anchor = MSO_ANCHOR.TOP
        for i, line in enumerate(sql.split('\n')):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = line
            p.font.name = 'Consolas'
            p.font.size = Pt(font_size)
            p.font.color.rgb = CODE_COLOR
            p.space_after = Pt(1)
            p.alignment = PP_ALIGN.LEFT
        return box

    def add_chart_title(slide, title, left, top, width, height=0.28):
        tx = slide.shapes.add_textbox(left, top, width, Inches(height))
        p = tx.text_frame.paragraphs[0]
        p.text = title
        p.font.name = TEMPLATE_FONT
        p.font.size = Pt(14)
        p.font.bold = True
        p.font.color.rgb = primary_color
        p.alignment = PP_ALIGN.CENTER
        return tx

    def add_bar_chart(slide, title, categories, values, left, top, width, height,
                      axis_max=None, orientation="vertical"):
        add_chart_title(slide, title, left, top, width)
        chart_top = top + Inches(0.42)
        chart_height = height - Inches(0.42)
        axis_max = axis_max or max(values)
        plot_left = left + Inches(0.35 if orientation == "vertical" else 1.25)
        plot_top = chart_top + Inches(0.1)
        plot_width = width - Inches(0.65 if orientation == "vertical" else 1.55)
        plot_height = chart_height - Inches(0.65 if orientation == "vertical" else 0.35)
        axis = slide.shapes.add_connector(1, plot_left, plot_top + plot_height, plot_left + plot_width, plot_top + plot_height)
        axis.line.color.rgb = RGBColor(0x99, 0x99, 0x99)
        axis.line.width = Pt(1)
        if orientation == "vertical":
            bar_gap = Inches(0.12)
            bar_slot = plot_width / len(values)
            for i, (cat, value) in enumerate(zip(categories, values)):
                x = plot_left + i * bar_slot + bar_gap
                bar_w = bar_slot - 2 * bar_gap
                bar_h = plot_height * (value / axis_max)
                y = plot_top + plot_height - bar_h
                rect = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, bar_w, bar_h)
                rect.fill.solid()
                rect.fill.fore_color.rgb = primary_color
                rect.line.color.rgb = primary_color
                label = slide.shapes.add_textbox(x, y - Inches(0.22), bar_w, Inches(0.2))
                p = label.text_frame.paragraphs[0]
                p.text = f"{value}"
                p.font.name = TEMPLATE_FONT
                p.font.size = Pt(MIN_TABLE_PT)
                p.font.bold = True
                p.font.color.rgb = BODY_COLOR
                p.alignment = PP_ALIGN.CENTER
                cat_box = slide.shapes.add_textbox(x - Inches(0.08), plot_top + plot_height + Inches(0.06), bar_w + Inches(0.16), Inches(0.42))
                p = cat_box.text_frame.paragraphs[0]
                p.text = cat.replace("\n", "\n")
                p.font.name = TEMPLATE_FONT
                p.font.size = Pt(MIN_TABLE_PT)
                p.font.color.rgb = BODY_COLOR
                p.alignment = PP_ALIGN.CENTER
        else:
            bar_gap = Inches(0.12)
            bar_slot = plot_height / len(values)
            for i, (cat, value) in enumerate(zip(categories, values)):
                y = plot_top + i * bar_slot + bar_gap
                bar_h = bar_slot - 2 * bar_gap
                # A floor of one third of the bar height, so a genuinely small
                # value still reads as a short bar. Products (17) against order
                # items (6,320) is 0.3% of the axis and rendered as a hairline,
                # which looks like a drawing fault rather than a small number.
                bar_w = max(plot_width * (value / axis_max), int(bar_h / 3))
                cat_box = slide.shapes.add_textbox(left, y - Inches(0.02), Inches(1.15), bar_h + Inches(0.04))
                p = cat_box.text_frame.paragraphs[0]
                p.text = cat
                p.font.name = TEMPLATE_FONT
                p.font.size = Pt(MIN_TABLE_PT)
                p.font.color.rgb = BODY_COLOR
                p.alignment = PP_ALIGN.RIGHT
                rect = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, plot_left, y, bar_w, bar_h)
                rect.fill.solid()
                rect.fill.fore_color.rgb = primary_color
                rect.line.color.rgb = primary_color
                label = slide.shapes.add_textbox(plot_left + bar_w + Inches(0.06), y - Inches(0.02), Inches(0.65), bar_h + Inches(0.04))
                p = label.text_frame.paragraphs[0]
                p.text = f"{value}"
                p.font.name = TEMPLATE_FONT
                p.font.size = Pt(MIN_TABLE_PT)
                p.font.bold = True
                p.font.color.rgb = BODY_COLOR

    def add_plain_line(slide, text, top_inches=6.28, font_size=13):
        """One jargon-free sentence, in the same place on every technical slide.

        Slide 13 already carried a line like this and it was the clearest thing
        on the slide; the value comes from it being in the same position, in the
        same words-per-line budget, every time.
        """
        bar = slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.85), Inches(top_inches), Inches(11.5), Inches(0.52))
        bar.fill.solid()
        bar.fill.fore_color.rgb = RGBColor(0xF3, 0xF6, 0xFB)
        bar.line.color.rgb = RGBColor(0xC9, 0xD6, 0xE8)
        bar.line.width = Pt(0.75)
        tf = bar.text_frame
        tf.word_wrap = True
        tf.margin_left = Inches(0.14)
        tf.margin_right = Inches(0.14)
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        run = p.add_run()
        run.text = "In plain terms:  "
        run.font.bold = True
        run2 = p.add_run()
        run2.text = text
        for r in (run, run2):
            r.font.name = TEMPLATE_FONT
            r.font.size = Pt(font_size)
            r.font.color.rgb = BODY_COLOR
        p.alignment = PP_ALIGN.LEFT
        return bar

    def _write_segments(tf, paragraphs, size, align=PP_ALIGN.LEFT, color=BODY_COLOR,
                        font=TEMPLATE_FONT, space_after=0):
        """Write paragraphs made of (text, bold[, color[, size]]) segments."""
        for i, segments in enumerate(paragraphs):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = align
            p.space_after = Pt(space_after)
            if isinstance(segments, str):
                segments = [(segments, False)]
            for text, bold, *extra in segments:
                run = p.add_run()
                run.text = text
                run.font.name = font
                run.font.bold = bold
                run.font.color.rgb = extra[0] if extra and extra[0] is not None else color
                run.font.size = Pt(extra[1] if len(extra) > 1 else size)

    def add_rich_box(slide, paragraphs, left, top, width, height, fill, border=primary_color,
                     font_size=15, align=PP_ALIGN.CENTER, space_after=0):
        """A box like add_flat_box, for text that mixes bold and normal runs. Inches."""
        shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top),
                                       Inches(width), Inches(height))
        shape.adjustments[0] = min(0.09 / min(width, height), 0.5)
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill
        shape.line.color.rgb = border
        shape.line.width = Pt(1)
        shape.shadow.inherit = False
        tf = shape.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf.margin_left = tf.margin_right = Inches(0.1)
        tf.margin_top = tf.margin_bottom = Inches(0.04)
        _write_segments(tf, paragraphs, max(font_size, MIN_LABEL_PT), align, space_after=space_after)
        return shape

    def add_rich_text(slide, paragraphs, left, top, width, height, font_size=16,
                      align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
        box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
        tf = box.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = anchor
        tf.margin_left = tf.margin_right = Inches(0.04)
        tf.margin_top = tf.margin_bottom = Inches(0.02)
        _write_segments(tf, paragraphs, max(font_size, MIN_LABEL_PT), align)
        return box

    def add_arrow(slide, x1, y1, x2, y2, color=primary_color):
        line = slide.shapes.add_connector(1, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
        line.line.color.rgb = color
        line.line.width = Pt(1.75)
        ln = line.line._get_or_add_ln()
        ln.append(ln.makeelement('{http://schemas.openxmlformats.org/drawingml/2006/main}tailEnd', {'type': 'triangle'}))
        return line

    def add_walk_table(slide, rows, left, top, widths, heights, code_columns=(), row_fills=None):
        """Header plus body rows. A cell is text, or a list of lines / segment lists."""
        tbl = slide.shapes.add_table(len(rows), len(widths), Inches(left), Inches(top),
                                     Inches(sum(widths)), Inches(sum(heights))).table
        for i, width in enumerate(widths):
            tbl.columns[i].width = Inches(width)
        for r, row in enumerate(rows):
            tbl.rows[r].height = Inches(heights[r])
            for c, value in enumerate(row):
                cell = tbl.cell(r, c)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                cell.margin_left = cell.margin_right = Inches(0.1)
                cell.margin_top = cell.margin_bottom = Inches(0.03)
                cell.fill.solid()
                paragraphs = value if isinstance(value, list) else [value]
                if r == 0:
                    cell.fill.fore_color.rgb = primary_color
                    _write_segments(cell.text_frame, [[(t, True)] for t in paragraphs], 15,
                                    PP_ALIGN.CENTER, RGBColor(255, 255, 255))
                    continue
                cell.fill.fore_color.rgb = (row_fills[r - 1] if row_fills else
                                            RGBColor(0xCF, 0xD5, 0xE8) if r % 2 else RGBColor(0xF2, 0xF3, 0xF9))
                code = c in code_columns
                if c == 0 and not code:
                    paragraphs = [[(t, True)] if isinstance(t, str) else t for t in paragraphs]
                _write_segments(cell.text_frame, paragraphs, 14 if code else 15,
                                font=CODE_FONT if code else TEMPLATE_FONT)
        return tbl

    # 17-18 — every figure below is read out of the committed result artifact
    # at build time. Nothing on these two slides is typed by hand, so the deck
    # cannot drift from the evidence: re-run a benchmark, rebuild, and the
    # slide changes with it. A missing artifact renders as "not measured"
    # rather than silently leaving the previous run's number on screen.
    def _metric(payload, key, default="not measured"):
        if not payload:
            return default
        m = (payload.get("metrics") or {}).get(key)
        if not m:
            return default
        return f"{m['n']}/{m['of']} ({m['value']:.1f}%)"

    live = load_result_json('nopcommerce_500_live_benchmark_results.json')
    gold_alignment = load_result_json('nopcommerce_421_end_to_end_gold_sql_alignment.json')
    suite = load_result_json('report_suite_results.json')
    diff = load_result_json('report_differential_results.json')

    def _gold_metric(payload, key, default="not measured"):
        if not payload:
            return default
        metric = (payload.get("metrics") or {}).get(key)
        if not metric:
            return default
        return f"{metric['n']}/{metric['of']} ({metric['value']:.1f}%)"

    generated_line = "not measured"
    if gold_alignment:
        counts = gold_alignment.get("denominators") or {}
        generated_line = f"{counts.get('live_sql_generated_and_executed', 'not measured')}/{counts.get('supported_in_corpus', 'not measured')}"

    def _report_mismatches(payload):
        """Group the reports that did not match by the reason the verifier recorded."""
        if not payload:
            return [["not measured", "not measured"]]
        rows, labels, no_sql, other = [], [], [], []
        for result in payload["results"]:
            if result["match"]:
                continue
            problem = (result.get("problems") or [""])[0]
            count = re.match(r"row count mismatch: AEGIS=(\d+) oracle=(\d+)", problem)
            if count:
                rows.append("%s (%s vs. %s)" % (result["report"], count.group(1), count.group(2)))
            elif "label mismatch" in problem:
                labels.append(result["report"])
            elif "did not produce SQL" in problem:
                no_sql.append(result["report"])
            else:
                other.append(result["report"])
        groups = [("Different number of rows", rows),
                  ("Customer name shown, reference uses email", labels),
                  ("No SQL produced", no_sql), ("Other difference", other)]
        return [[name, ", ".join(reports)] for name, reports in groups if reports]

    def _live_case(question_id):
        """One recorded question from the live run, as the walkthrough slides show it."""
        for result in (live or {}).get("results", []):
            if result["id"] == question_id:
                return result
        raise ValueError("%s is missing from the live benchmark results" % question_id)

    def _same_sql(shown, recorded):
        """Stop the build if the SQL laid out on a slide is not the recorded SQL."""
        if " ".join(shown.split()) != " ".join(recorded.split()):
            raise ValueError("the SQL on the slide no longer matches the recorded SQL:\n" + recorded)

    # The question followed from Architecture to the result, and its answer.
    example = _live_case("NQ257")
    example_question = "“%s”" % example["prompt"]
    with open(os.path.join(presentation_assets_dir, "nq257_product_revenue_by_category.json"), encoding="utf-8") as fh:
        example_rows = json.load(fh)["rows"]

    # One function per slide. The order they are shown in, and the numbers in the
    # footer, come only from DECK below, so moving a slide is a one-line change
    # and editing one never means reading the others.

    def slide_title():
        add_title_slide(notes=
            "সম্মানিত সভাপতি ও কমিটির সদস্যবৃন্দ, আজ আমি AEGIS নিয়ে আমার গবেষণা উপস্থাপন করছি। "
            "এটি LLM-এর সহায়তায় নিরাপদ প্রাকৃতিক ভাষাভিত্তিক বিশ্লেষণের জন্য একটি নিয়ন্ত্রণভিত্তিক আর্কিটেকচার। "
            "আমি মো. রিয়াজ, এবং আমার গবেষণার তত্ত্বাবধায়ক মিসেস সাহেলা রহমান।")

    def slide_outline():
        s = add_content_slide("Outline")
        add_bullet_text(s, "1. Introduction and Problem Statement\n2. Literature Review\n3. Objectives and Contributions\n4. Research Methodology\n5. AEGIS System Architecture\n6. Semantic Layer and Compiler Rules\n7. Dataset and Prototype\n8. Evaluation\n9. Limitations, Conclusion, Future Work, and References", Inches(1.55), Inches(1.68), Inches(10.3), Inches(4.75), font_size=18)

    def slide_introduction():
        s = add_content_slide("Introduction")
        add_bullet_text(s, "Motivation:\n- E-commerce systems store rich operational data, but built-in dashboards answer only a fixed set of questions.\n- When users need new analytical combinations, the request usually depends on a developer or BI person to translate it into report logic.\n- Natural language analytics can reduce that delay for managers, sales teams, and administrators.\n\nCentral Tension:\n- Direct LLM-to-SQL systems are flexible, but the model writes executable database code.\n- A safe analytics system should understand the question without giving the model authority to create arbitrary SQL.\n\nAEGIS Direction:\n- Use the LLM for intent extraction only.\n- Use deterministic semantic mapping and SQL compilation for execution.", Inches(1.2), Inches(1.62), Inches(11.0), Inches(5.18), font_size=16)

    def slide_problem_statement():
        s = add_content_slide("Problem Statement")
        add_problem_statement_text(s, Inches(1.2), Inches(1.92), Inches(11.0), Inches(4.38), font_size=16)

    def slide_idea_in_one_picture():
        # 5 — the whole thesis in one picture, before any technical slide.
        # Placed here deliberately: everything after this can be checked against it,
        # so a non-specialist listener has somewhere to stand for the next ten
        # slides instead of tracking eight unfamiliar stage names in the abstract.
        s = add_content_slide("The Idea in One Picture")
        add_bullet_text(
            s,
            "In a restaurant, the waiter writes down what you want — the dish, how many plates. "
            "The waiter never walks into the kitchen and cooks it.",
            Inches(1.1), Inches(1.5), Inches(11.1), Inches(0.8), font_size=17)
        add_flat_box(s, "Waiter\ntakes the order", Inches(1.25), Inches(2.5), Inches(3.0), Inches(1.0), light_blue, primary_color, font_size=15)
        add_flat_box(s, "Order form\nfixed fields only", Inches(5.0), Inches(2.5), Inches(3.0), Inches(1.0), soft_green, primary_color, font_size=15)
        add_flat_box(s, "Kitchen\ncooks the dish", Inches(8.75), Inches(2.5), Inches(3.0), Inches(1.0), light_blue, primary_color, font_size=15)
        for x1, x2 in [(4.25, 5.0), (8.0, 8.75)]:
            line = s.shapes.add_connector(1, Inches(x1), Inches(3.0), Inches(x2), Inches(3.0))
            line.line.color.rgb = primary_color
            line.line.width = Pt(2)
        tbl = s.shapes.add_table(4, 3, Inches(1.25), Inches(3.85), Inches(10.5), Inches(2.05)).table
        for i, w in enumerate([3.0, 3.75, 3.75]):
            tbl.columns[i].width = Inches(w)
        add_header_row(tbl, ["In the restaurant", "In AEGIS", "What it cannot do"], size=12.5)
        rows = [
            ["The waiter", "The language model", "Cannot write or run SQL"],
            ["The order form", "The Intent Object", "Has no field for SQL or joins"],
            ["The kitchen", "The SQL compiler", "Cannot accept anything outside the approved list"],
        ]
        for r, row in enumerate(rows, start=1):
            for c, value in enumerate(row):
                set_cell(tbl.cell(r, c), value, size=12.5, bold=(c == 0),
                         fill=(RGBColor(0xF5, 0xF7, 0xFB) if r % 2 == 0 else None))
        style_table(tbl, margin_left=0.07, margin_right=0.07, margin_top=0.03, margin_bottom=0.03)
        add_plain_line(s, "AI for understanding the question; system rules for execution.")

    def slide_literature_review():
        s = add_content_slide("Literature Review")
        tbl = s.shapes.add_table(6, 3, Inches(0.78), Inches(1.55), Inches(11.82), Inches(4.4)).table
        widths = [1.65, 5.25, 4.92]
        for i, w in enumerate(widths):
            tbl.columns[i].width = Inches(w)
        add_header_row(tbl, ["Work", "Approach", "Gap / Opportunity for AEGIS"], size=12)
        literature_rows = [
            ["NaLIR [1]", "Translates natural language into SQL, using interaction to resolve ambiguity.", "Opportunity to combine ambiguity handling with an approved semantic layer for query construction."],
            ["nl4dv [2]", "Takes a natural-language query and tabular data, then outputs data attributes, analytic tasks, and suggested visualization specifications as JSON.", "Focuses on visualization; opportunity to address controlled SQL construction."],
            ["RAT-SQL [3]", "Uses relation-aware schema encoding to improve table and column linking before the model generates SQL.", "Improves schema selection, but the model still writes the final SQL; business definitions remain inferred rather than approved."],
            ["PICARD [4]", "Uses incremental parsing to reject invalid tokens during model-generated SQL.", "Constrains SQL syntax during decoding, but does not replace model-authored query meaning with approved definitions."],
            ["G-SQL [5] / TriSQL [6]", "G-SQL maps question terms to the schema and uses guided templates; TriSQL selects relevant schema, generates SQL, and refines it based on query complexity.", "Opportunity to combine LLM-based intent extraction with SQL compiled from an approved semantic layer."],
        ]
        for r, row in enumerate(literature_rows, start=1):
            for c, text in enumerate(row):
                set_cell(tbl.cell(r, c), text, size=12, bold=(c == 0), fill=(RGBColor(0xF5, 0xF7, 0xFB) if r % 2 == 0 else None))
        style_table(tbl, margin_left=0.04, margin_right=0.04, margin_top=0.015, margin_bottom=0.015)
        add_plain_line(s, "AEGIS separates language understanding from SQL construction: the LLM extracts intent; an approved semantic layer and deterministic compiler produce SQL.", top_inches=6.25, font_size=13)

    def slide_objectives():
        s = add_content_slide("Objectives and Contributions")
        tbl = s.shapes.add_table(5, 2, Inches(0.9), Inches(1.8), Inches(11.55), Inches(4.6)).table
        tbl.columns[0].width = Inches(4.0)
        tbl.columns[1].width = Inches(7.55)
        add_header_row(tbl, ["Objective", "Contribution"], size=17)
        rows = [
            ["Reduce execution risk", "Separate natural-language understanding from SQL creation."],
            ["Make analytics auditable", "Define metrics, dimensions, filters, join paths, and output shapes in a semantic layer."],
            ["Assess answer coverage and boundary decisions", "Run 500 fixed questions through the live model: 425 to answer, and 75 to decline or clarify."],
            ["Check query meaning and returned values", "Compare generated queries with Gold SQL, and results with 20 reference reports, on a nopCommerce [7] test database."],
        ]
        for r, row in enumerate(rows, start=1):
            for c, text in enumerate(row):
                set_cell(tbl.cell(r, c), text, size=17, bold=(c == 0), fill=(RGBColor(0xF5, 0xF7, 0xFB) if r % 2 == 0 else None))
        style_table(tbl)

    def slide_methodology():
        # 8 — Design-Science Research is the method: an evaluated artifact is
        # designed, built, assessed against fixed evidence, then refined.
        s = add_content_slide(
            "Research Methodology",
            notes="""এই গবেষণায় Design-Science Research অনুসরণ করা হয়েছে। প্রথমে দেখেছি, মডেল সরাসরি SQL লিখলে কী সমস্যা হয়। এরপর AEGIS-এর নকশা করেছি। নকশাটি পরীক্ষার জন্য একটি system-এ, nopCommerce-এ, prototype বানিয়েছি। শেষে fixed evaluation evidence দিয়ে পরীক্ষা করে পাওয়া defect—যেমন grain, mandatory filter, customer grouping, ও time-anchor—refine করেছি।""")
        methodology_steps = [
            ("1. Analyze problem", "SQL written by a model can break reporting rules, count the wrong records, or be hard to reuse."),
            ("2. Design AEGIS artifact", "Typed intent, semantic layer, deterministic compiler, and terminal outcomes."),
            ("3. Build prototype", "The design implemented for one test system, nopCommerce with MySQL."),
            ("4. Evaluate", "500 live questions, a Gold SQL review, and 20 reference reports."),
            ("5. Refine", "Use findings to correct grain, filters, identity grouping, and time anchors."),
        ]
        tbl = s.shapes.add_table(6, 2, Inches(0.78), Inches(1.52), Inches(7.05), Inches(4.72)).table
        tbl.columns[0].width = Inches(2.30)
        tbl.columns[1].width = Inches(4.75)
        add_header_row(tbl, ["Design-Science step", "How it was applied in this research"], size=15)
        for r, row in enumerate(methodology_steps, start=1):
            for c, value in enumerate(row):
                set_cell(tbl.cell(r, c), value, size=15, bold=(c == 0),
                         fill=(RGBColor(0xF5, 0xF7, 0xFB) if r % 2 == 0 else None))
        style_table(tbl, margin_left=0.07, margin_right=0.07, margin_top=0.03, margin_bottom=0.03)

        flow_x, flow_w, flow_h = 8.35, 3.90, 0.54
        flow_items = ["Analyze", "Design", "Build", "Evaluate", "Refine"]
        for i, label in enumerate(flow_items):
            top = 1.58 + i * 0.82
            add_flat_box(s, label, Inches(flow_x), Inches(top), Inches(flow_w), Inches(flow_h),
                         soft_green if i in (1, 4) else light_blue, primary_color, font_size=15)
            if i < len(flow_items) - 1:
                arrow = s.shapes.add_connector(1, Inches(flow_x + flow_w / 2), Inches(top + flow_h),
                                               Inches(flow_x + flow_w / 2), Inches(top + 0.82))
                arrow.line.color.rgb = primary_color
                arrow.line.width = Pt(1.8)

    # Slides from here to slide_no_answer follow one recorded question through
    # the pipeline. Intent, SQL and counts are read from the live run.

    def slide_architecture():
        s = add_content_slide("Proposed AEGIS Architecture: One Question, Seven Stages")
        add_rich_box(s, [[("Our example question:  ", True, primary_color), (example_question, False)]],
                     3.2, 1.8, 6.93, 0.52, white, font_size=17)
        stages = [
            ("LLM Intent Parser", "Reads the question and fills a form", light_blue),
            ("Structured Intent Validator", "Checks every field of the form", soft_green),
            ("Semantic Mapper", "Looks up our approved definitions", soft_green),
            ("Permission Rewriter", "Place for access rules (design point)", RGBColor(0xF5, 0xF5, 0xF5)),
            ("Query Compiler and Executor", "Builds, checks and runs the SQL", soft_green),
            ("Visualization Selector", "Picks a chart or a table", soft_green),
            ("Widget Engine", "Saves the report for reuse", soft_green),
        ]
        left, width, gap = 0.72, 1.56, 0.16
        add_rich_box(s, [[("The model", True, white)]], left, 2.5, width, 0.42, primary_color)
        add_rich_box(s, [[("Application code with fixed rules: the model is not called again", True, white)]],
                     left + width + gap, 2.5, 6 * width + 5 * gap, 0.42, dark_green, dark_green)
        for i, (name, role, fill) in enumerate(stages):
            x = left + i * (width + gap)
            add_rich_box(s, [[(str(i + 1), True, primary_color, 18)], [(name, True, primary_color, 14)], [(role, False, None, 13)]],
                         x, 3.05, width, 1.95, fill, space_after=3)
            if i < len(stages) - 1:
                add_arrow(s, x + width, 4.02, x + width + gap, 4.02)
        exit_left = left + width + gap
        exit_width = 2 * width + gap
        add_rich_box(s, [[("Unclear: ask the user", True)], [("Outside the list: decline", True)]],
                     exit_left, 5.42, exit_width, 0.68, soft_amber, amber, font_size=14)
        add_arrow(s, exit_left + exit_width / 2, 5.0, exit_left + exit_width / 2, 5.42, amber)
        add_rich_text(s, ["In both cases no SQL is built. The five step slides follow the example question through these stages."],
                      exit_left + exit_width + 0.25, 5.45, 6.3, 0.65, font_size=15, anchor=MSO_ANCHOR.MIDDLE)
        add_plain_line(s, "The AI only understands the question. Rules that we wrote decide what the database runs.", font_size=15)

    def slide_step1_form():
        intent = example["parsed_intent"]
        s = add_content_slide("Step 1: The Model Fills a Form")
        add_rich_box(s, [[("User asks", True, primary_color)], example_question], 0.72, 1.85, 3.55, 1.0, white)
        add_rich_box(s, [[("Language model", True, primary_color)], "reads the question and our approved list of names"],
                     0.72, 3.3, 3.55, 1.15, light_blue)
        add_rich_box(s, [[("No SQL in the form", True, primary_color)],
                         "It has no field for a query, a table or a join. Step 2 rejects unknown names."],
                     0.72, 4.9, 3.55, 1.15, soft_amber, amber)
        add_arrow(s, 2.5, 2.85, 2.5, 3.3)
        add_arrow(s, 4.27, 3.87, 4.75, 3.87)
        add_rich_text(s, [[("The Intent Object returned for our question", True, primary_color)]], 4.75, 1.8, 7.85, 0.4, font_size=17)
        add_walk_table(s, [
            ["Field", "Model’s answer", "Meaning"],
            ["Task class", intent["intent_class"], "One measure, split into groups"],
            ["Measure", intent["metric_term"], "Product revenue"],
            ["Grouping", intent["dimension_term"], "One row for each category"],
            ["Time window", intent["time_term"] or "(empty)", "No period was asked for"],
            ["Filters", str(intent["filters"] or "(empty)"), "No condition was asked for"],
            ["Confidence", intent["confidence"], "The model reported no doubt"],
        ], 4.75, 2.25, [2.0, 2.55, 3.3], [0.51] * 7, code_columns=(1,))
        add_rich_text(s, ["Source: recorded live run, question NQ257, 11 December 2026. Main fields shown."], 4.75, 5.88, 7.85, 0.35, font_size=12)
        add_plain_line(s, "Like a waiter’s order form: fixed boxes, filled with names from our menu.", font_size=15)

    def slide_step2_meaning():
        s = add_content_slide("Step 2: Every Name Is Checked and Given Its Meaning")
        add_rich_text(s, [[("The semantic layer is our dictionary: ", True, primary_color),
                           ("approved name, business meaning, and the exact database expression.", False)]], 0.72, 1.76, 11.88, 0.4, font_size=17)
        add_walk_table(s, [
            ["Name in the form", "Approved business meaning", "What the database will use"],
            ["line_item_revenue", "Product revenue: sum of item prices before tax", "SUM(oi.PriceExclTax)"],
            ["category_name", "Name of the product category", "c.Name"],
            ["segment", "Report shape: one measure for each group", "SELECT ... GROUP BY ..."],
            ["(always added)", "Deleted orders and products must not be counted", "o.Deleted = 0, p.Deleted = 0"],
        ], 0.72, 2.28, [2.75, 5.0, 4.13], [0.5] * 5, code_columns=(0, 2))
        for x, name, meaning, fill, border in [
            (0.72, "ANSWER", "All names are approved. Build the query.", soft_green, dark_green),
            (4.76, "CLARIFY", "In scope but unclear. Ask the user.", soft_amber, amber),
            (8.80, "REJECT", "Not in the approved definitions. Stop.", soft_red, dark_red),
        ]:
            add_rich_box(s, [[(name, True, border, 17)], meaning], x, 5.05, 3.8, 0.98, fill, border)
        add_plain_line(s, "Our question passes: both names are in the dictionary, so it gets ANSWER and moves on.", font_size=15)

    def slide_step3_sql():
        s = add_content_slide("Step 3: The Compiler Assembles the SQL")
        parts = [
            (["SELECT c.Name AS label,", "       SUM(oi.PriceExclTax) AS value"],
             "Dictionary (Step 2): ", "category name and product revenue", light_blue, 0.68),
            (["FROM `Order` o",
              "LEFT JOIN `OrderItem` oi ON o.Id = oi.OrderId",
              "LEFT JOIN `Product` p ON oi.ProductId = p.Id",
              "LEFT JOIN `Product_Category_Mapping` pcm",
              "       ON p.Id = pcm.ProductId",
              "LEFT JOIN `Category` c ON pcm.CategoryId = c.Id"],
             "Declared join path: ", "Order, item, product, category. The program finds the route on a fixed map.", soft_green, 1.72),
            (["WHERE 1=1 AND o.Deleted = 0 AND p.Deleted = 0"],
             "Mandatory rules: ", "added because these tables are used", soft_amber, 0.55),
            (["GROUP BY c.Name ORDER BY value desc", "LIMIT 100"],
             "Report template: ", "“segment”, with a default cap of 100 rows", RGBColor(0xEF, 0xE6, 0xF5), 0.68),
        ]
        _same_sql(" ".join(line for part in parts for line in part[0]), example["sql"])
        add_walk_table(s, [["Final SQL (complete)", "Where this part comes from"]]
                       + [[lines, [[(source, True), (detail, False)]]] for lines, source, detail, _, _ in parts],
                       0.72, 1.85, [7.75, 4.13], [0.4] + [part[4] for part in parts],
                       code_columns=(0,), row_fills=[part[3] for part in parts])
        add_plain_line(s, "The query is built from parts we approved. The model wrote none of it, and the same form gives the same SQL.", font_size=15)

    def slide_step4_result():
        if len(example_rows) != example["row_count"]:
            raise ValueError("the result rows no longer match the recorded row count")
        s = add_content_slide("Step 4: The SQL Is Checked, Run and Shown")
        steps = [
            ("1. Screen:  ", "Stop if a forbidden word such as INSERT, UPDATE, DELETE or DROP appears", soft_amber),
            ("2. Run:  ", "MySQL executes the query and returns %d rows, one for each category with sales" % len(example_rows), light_blue),
            ("3. Show:  ", "The numbers on the chart come from the database, not from the model", soft_green),
        ]
        for i, (name, detail, fill) in enumerate(steps):
            y = 1.85 + i * 1.12
            add_rich_box(s, [[(name, True, primary_color), (detail, False)]], 0.72, y, 4.6, 0.88, fill, align=PP_ALIGN.LEFT)
            if i < len(steps) - 1:
                add_arrow(s, 3.02, y + 0.88, 3.02, y + 1.12)
        add_rich_box(s, [[("Separate check:  ", True, primary_color),
                          ("the “Sales by category” reference query returned the same %d rows" % len(example_rows), False)]],
                     0.72, 5.21, 4.6, 0.86, white, align=PP_ALIGN.LEFT)
        data = CategoryChartData(number_format='0.0')
        data.categories = [row["label"] for row in example_rows]
        data.add_series("Product revenue (million)", [row["value"] / 1e6 for row in example_rows])
        chart = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(5.6), Inches(1.78), Inches(7.0), Inches(4.05), data).chart
        chart.has_legend = False
        chart.has_title = True
        _write_segments(chart.chart_title.text_frame,
                        [[("Product Revenue by Category (million, synthetic test data)", True, primary_color)]], 15, PP_ALIGN.CENTER)
        plot = chart.plots[0]
        plot.gap_width = 45
        plot.has_data_labels = True
        plot.data_labels.number_format = '0.0'
        plot.data_labels.number_format_is_linked = False
        plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
        for font in (plot.data_labels.font, chart.category_axis.tick_labels.font):
            font.size = Pt(14)
            font.name = TEMPLATE_FONT
            font.color.rgb = BODY_COLOR
        plot.series[0].format.fill.solid()
        plot.series[0].format.fill.fore_color.rgb = primary_color
        chart.category_axis.reverse_order = True
        chart.category_axis.has_major_gridlines = False
        chart.category_axis.format.line.color.rgb = RGBColor(0x99, 0x99, 0x99)
        chart.value_axis.visible = False
        chart.value_axis.has_major_gridlines = False
        chart.value_axis.minimum_scale = 0
        chart.value_axis.maximum_scale = max(row["value"] for row in example_rows) / 1e6 * 1.14
        add_rich_text(s, ["2,500 seeded orders. The prototype draws this as a pie chart; bars are easier to read here."], 5.6, 5.83, 7.0, 0.3, font_size=12)
        add_plain_line(s, "One plain question became a checked query, and the database supplied every number.", font_size=15)

    def slide_no_answer():
        s = add_content_slide("When AEGIS Does Not Answer")
        cases = [
            (0.72, "NQ447", "CLARIFY", soft_amber, amber, "Total shipping cost is defined, but cost per delivered order is not.", "AEGIS asks which calculation is meant."),
            (6.79, "NQ437", "REJECT", soft_red, dark_red, "Supplier and late delivery are not in the approved definitions.", "AEGIS says so and stops."),
        ]
        for x, question_id, decision, fill, border, reason, action in cases:
            case = _live_case(question_id)
            if case["resolution_outcome"] != decision.lower() or case["sql"]:
                raise ValueError("%s is no longer recorded as %s without SQL" % (question_id, decision))
            # Both examples must come from the boundary questions counted below.
            if case["capability"] != "boundary":
                raise ValueError("%s is not one of the boundary questions" % question_id)
            question = case["prompt"][0].upper() + case["prompt"][1:]
            add_rich_box(s, [[("Question:  ", True, primary_color), ("“%s”" % question, False)]], x, 1.85, 5.81, 0.62, white, font_size=16)
            add_arrow(s, x + 2.9, 2.47, x + 2.9, 2.75)
            add_rich_box(s, [[("What is wrong:  ", True, primary_color), (reason, False)]], x, 2.75, 5.81, 0.78, light_blue)
            add_arrow(s, x + 2.9, 3.53, x + 2.9, 3.81)
            add_rich_box(s, [[(decision, True, border, 20)], action + "  No SQL is built."], x, 3.81, 5.81, 0.95, fill, border, font_size=16)
        metrics = live["metrics"]
        rejected, clarified = metrics["boundary_rejected"]["n"], metrics["boundary_clarified"]["n"]
        total = metrics["boundary_rejected"]["of"]
        add_rich_text(s, [[("Live test: %d questions that should be declined or clarified" % total, True, primary_color)]],
                      0.72, 4.92, 11.88, 0.35, font_size=16, align=PP_ALIGN.CENTER)
        for x, count, label in [(0.72, rejected, "rejected"), (4.76, clarified, "asked for clarification"),
                                (8.80, total - rejected - clarified, "answered")]:
            add_rich_box(s, [[("%d  " % count, True, primary_color, 24), (label, False, None, 16)]], x, 5.32, 3.8, 0.78, white, pale_border)
        add_plain_line(s, "If a term is unclear or not defined, the user gets a question or a refusal, not a guessed number.", font_size=15)

    def slide_semantic_layer():
        # Comes before Step 1: the walkthrough uses "approved names", so the
        # audience needs to know first what is approved and who declares it.
        # The diagram is drawn as shapes because the picture version was too
        # small to read once projected.
        s = add_content_slide("The Semantic Layer: What AEGIS Is Allowed to Use")
        add_rich_box(s, [""], 0.72, 1.85, 6.25, 4.2, RGBColor(0xF7, 0xFB, 0xF5), dark_green)
        add_rich_text(s, [[("What may be asked", True, dark_green)]], 0.9, 1.95, 5.9, 0.38, font_size=16, align=PP_ALIGN.CENTER)
        for i, (name, sample) in enumerate([
            ("Approved measures", "revenue, order count"),
            ("Approved groupings", "category, date"),
            ("Filters and time rules", "status, this month"),
        ]):
            add_rich_box(s, [[(name, True, primary_color, 15)], [(sample, False, None, 14)]],
                         0.92 + i * 1.98, 2.38, 1.88, 1.05, soft_green, dark_green)
        add_arrow(s, 3.84, 3.43, 3.84, 3.85, dark_green)
        add_rich_text(s, [[("How a checked request becomes a query", True, dark_green)]], 0.9, 3.85, 5.9, 0.38, font_size=16, align=PP_ALIGN.CENTER)
        chain = [("Checked request", light_blue), ("Report template", soft_green),
                 ("Declared join path", soft_green), ("Read-only SQL", light_blue)]
        for i, (name, fill) in enumerate(chain):
            x = 0.92 + i * 1.5
            add_rich_box(s, [[(name, True, primary_color, 15)]], x, 4.28, 1.32, 0.85, fill)
            if i < len(chain) - 1:
                add_arrow(s, x + 1.32, 4.7, x + 1.5, 4.7)
        add_rich_text(s, ["A name or link that is not declared here cannot become a query."],
                      0.9, 5.35, 5.9, 0.5, font_size=15, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        add_bullet_text(s, "Written once for each target system:\n- Business vocabulary: approved measures, groupings, filters, and time periods.\n- Measure definitions: SQL expressions for order count, revenue, average order value, and others.\n- Grouping definitions: status, customer, product, manufacturer, category, date, and geography.\n- Join policy: allowed tables and join paths from the nopCommerce [7] schema.\n- Output shapes: single value, table, matrix, and chart-ready data.",
                        Inches(7.25), Inches(1.85), Inches(5.35), Inches(4.2), font_size=16)
        add_plain_line(s, "It is a dictionary that people write. The model can only choose names from it.", font_size=15)

    def slide_compiler_method():
        # The walkthrough shows one question. This slide shows that the method is
        # general: same four steps, a different question, a different path.
        case = _live_case("NQ259")
        s = add_content_slide("How the Compiler Works for Any Question")
        steps = [
            ("1. Pick a template", "The task class chooses one fixed query shape."),
            ("2. Replace the names", "Each approved name is swapped for its SQL expression."),
            ("3. Find the joins", "A graph search finds the shortest path on the join map."),
            ("4. Add rules and screen", "Mandatory rules go in, values stay separate, and a forbidden word stops the query."),
        ]
        width, gap = 2.76, 0.28
        for i, (name, detail) in enumerate(steps):
            x = 0.72 + i * (width + gap)
            add_rich_box(s, [[(name, True, primary_color, 17)], [(detail, False, None, 15)]],
                         x, 1.82, width, 1.4, light_blue if i != 2 else soft_amber, space_after=2)
            if i < len(steps) - 1:
                add_arrow(s, x + width, 2.52, x + width + gap, 2.52)

        add_rich_text(s, [[("Step 3 on another question:  ", True, primary_color), ("“%s”" % case["prompt"], False)]],
                      0.72, 3.38, 11.88, 0.4, font_size=17)
        # Part of the declared join map. The build checks that the highlighted
        # tables are exactly the tables in the recorded SQL.
        path = [("Order", "Order"), ("OrderItem", "Order item"), ("Product", "Product"),
                ("Product_Manufacturer_Mapping", "Product to manufacturer"), ("Manufacturer", "Manufacturer")]
        used = re.findall(r"(?:FROM|JOIN) `(\w+)`", case["sql"])
        if used != [table for table, _ in path]:
            raise ValueError("the join path on the slide no longer matches the recorded SQL: %s" % used)
        grey, grey_line = RGBColor(0xF2, 0xF2, 0xF2), RGBColor(0xA6, 0xA6, 0xA6)
        node_w, node_h, step = 1.9, 0.62, 2.495
        top_y, mid_y, low_y = 3.88, 4.72, 5.56
        def node(name, col, y, fill, border, bold):
            add_rich_box(s, [[(name, bold, None, 14)]], 0.72 + col * step, y, node_w, node_h, fill, border)
        def link(c1, y1, c2, y2, color):
            add_arrow(s, 0.72 + c1 * step + node_w, y1 + node_h / 2, 0.72 + c2 * step, y2 + node_h / 2, color)
        link(0, mid_y, 1, top_y, grey_line)
        link(0, mid_y, 1, low_y, grey_line)
        link(1, low_y, 2, low_y, grey_line)
        link(2, mid_y, 3, low_y, grey_line)
        link(3, low_y, 4, low_y, grey_line)
        for name, col, y in [("Customer", 1, top_y), ("Address", 1, low_y), ("Country", 2, low_y),
                             ("Product to category", 3, low_y), ("Category", 4, low_y)]:
            node(name, col, y, grey, grey_line, False)
        for col in range(len(path) - 1):
            link(col, mid_y, col + 1, mid_y, dark_green)
        for col, (_, label) in enumerate(path):
            node(label, col, mid_y, soft_green, dark_green, True)
        add_rich_text(s, [[("Green: ", True, dark_green), ("the path this question uses. ", False),
                           ("Grey: ", True, SUBDETAIL_COLOR), ("other declared links.", False)]],
                      5.75, 3.9, 6.85, 0.5, font_size=14, align=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE)
        add_plain_line(s, "A new question changes the names and the path, not the method. No step asks the model to write SQL.", font_size=15)

    def slide_business_rules():
        # The rule types are the subject; nopCommerce appears only as the example.
        # The longer nopCommerce wording is in slide_backup_business_rules.
        s = add_content_slide(
            "Rules AEGIS Applies While Building SQL",
            notes="""এই slide-এর বিষয় AEGIS-এর নিয়ম, কোনো দোকানের নিয়ম নয়। SQL ঠিকমতো চললেও হিসাব ভুল হতে পারে, তাই তিন ধরনের নিয়ম semantic layer-এ আগেই ঘোষণা করা থাকে। এক, row grain: একটি record কী বোঝায়। Measure আর grouping-এর স্তর না মিললে AEGIS মানানসই measure নেয়, না থাকলে উত্তর দেয় না। উদাহরণে order total প্রতিটি item-এর সঙ্গে যোগ করলে একই টাকা বারবার গোনা হতো। দুই, mandatory predicate: কোনো table ব্যবহার হলেই তার শর্ত নিজে থেকে যোগ হয়, প্রশ্নে বলা না থাকলেও। তিন, time rule: কোন measure-এর সময় কোন তারিখ ধরে হিসাব হবে। নতুন system-এ বসালে এই ঘোষণাগুলো সেই system-এর জন্য লিখতে হবে। আমরা পরীক্ষা করেছি একটি nopCommerce database-এ; অন্য system-এ পরীক্ষা ভবিষ্যতের কাজ।""")
        add_rich_text(s, ["The semantic layer declares these rules for each deployment. The model does not decide them."],
                      0.72, 1.78, 11.88, 0.42, font_size=18)
        rows = [
            ["Rule type", "What AEGIS does", "Example from nopCommerce"],
            ["Row grain",
             "Each measure declares what one record represents. If the grouping does not fit, AEGIS uses a matching measure or declines.",
             "Revenue by category adds item amounts, not order totals."],
            ["Mandatory predicate",
             "A condition declared for a table is added whenever a query uses that table.",
             "Deleted orders, products and customers are left out."],
            ["Time rule",
             "Each measure declares which date a time period applies to.",
             "“Customers registered this month” uses the registration date."],
        ]
        tbl = s.shapes.add_table(len(rows), 3, Inches(0.72), Inches(2.4), Inches(11.88), Inches(3.55)).table
        for i, width in enumerate([2.45, 5.33, 4.1]):
            tbl.columns[i].width = Inches(width)
        add_header_row(tbl, rows[0], size=17)
        for row, height in zip(tbl.rows, [0.5, 1.15, 0.95, 0.95]):
            row.height = Inches(height)
        for r, row in enumerate(rows[1:], start=1):
            for c, text in enumerate(row):
                set_cell(tbl.cell(r, c), text, size=18, bold=(c == 0),
                         fill=(RGBColor(0xF5, 0xF7, 0xFB) if r % 2 == 0 else None))
        style_table(tbl, margin_left=0.1, margin_right=0.1, margin_top=0.03, margin_bottom=0.03)
        add_plain_line(s, "The rule types belong to AEGIS. The examples come from nopCommerce, the one system we tested.", font_size=15)

    def slide_step5_reuse():
        # Answers the third problem on the Problem Statement slide (repeatable
        # reports), which no other main slide did. Describes only what the
        # prototype does: one entry per resolved plan (widget_engine.py).
        intent = example["parsed_intent"]
        s = add_content_slide("Step 5: The Report Is Saved with Its Definition")
        left, width = 0.72, 4.7
        add_rich_box(s, [[("The checked request", True, primary_color)],
                         [(intent["metric_term"] + " by " + intent["dimension_term"], False, None, 14)]],
                     left, 1.85, width, 0.82, light_blue)
        add_arrow(s, left + width / 2, 2.67, left + width / 2, 2.98)
        add_rich_box(s, [[("An identifier is made from it", True, primary_color)], "Same request, same identifier"],
                     left, 2.98, width, 0.82, light_blue)
        add_arrow(s, left + width / 2, 3.8, left + width / 2, 4.11)
        add_rich_box(s, [[("Is this report already saved?", True)]], left, 4.11, width, 0.58, soft_amber, amber, font_size=16)
        half = (width - 0.2) / 2
        for i, (answer, action) in enumerate([("Yes: ", "keep one entry and update it"), ("No: ", "save a new report")]):
            x = left + i * (half + 0.2)
            add_arrow(s, x + half / 2, 4.69, x + half / 2, 5.05)
            add_rich_box(s, [[(answer, True, dark_green), (action, False)]], x, 5.05, half, 0.95, soft_green, dark_green)
        add_walk_table(s, [
            ["What is saved", "Why it matters"],
            ["Definition", "Measure, grouping, period and filters stay the same when the report is used again."],
            ["Checked SQL", "Anyone can see which query produced the numbers."],
            ["Display settings", "Chosen from the task and the result: one value as a card, rows as a table, groups or dates as a chart."],
        ], 5.75, 1.85, [1.9, 4.95], [0.45, 0.82, 0.68, 0.98])
        add_rich_text(s, [[("Back to Problem 3: ", True, primary_color),
                           ("a result without its definition is hard to use for recurring reporting.", False)]],
                      5.75, 5.1, 6.85, 0.85, font_size=17, anchor=MSO_ANCHOR.MIDDLE)
        add_plain_line(s, "AEGIS saves what the report means, not only the numbers it showed once.", font_size=15)

    def slide_output_generation():
        s = add_content_slide("Backup: Output Generation")
        fig = os.path.join(script_dir, 'figure-08-widget-lifecycle-slide.png')
        if os.path.exists(fig):
            add_fit_picture(s, fig, Inches(0.85), Inches(1.45), Inches(5.7), Inches(4.35))
        add_bullet_text(s, "Output is based on result shape, not model narration:\n- KPI: one numeric value with label.\n- Table: row/column data with responsive scrolling in the prototype.\n- Matrix: period columns such as today, week, month, year, and all time.\n- Chart-ready output: categories and values are produced from query results.\n\nThis lets the prototype show both the answer and the evidence path used to produce it.", Inches(6.8), Inches(1.78), Inches(5.45), Inches(4.45), font_size=14.2)

    def slide_prototype():
        s = add_content_slide("Prototype Used to Test AEGIS")
        add_bullet_text(s, "Prototype stack:\n- FastAPI backend for NL analytics requests.\n- MySQL seeded with nopCommerce-style [7] commerce data.\n- OpenAI-compatible LLM API for intent extraction.\n- Semantic-layer files define metrics, dimensions, filters, and output shapes.\n- Frontend shows answer output plus AEGIS stage evidence.", Inches(0.95), Inches(1.55), Inches(5.65), Inches(3.35), font_size=14.5)
        add_bar_chart(
            s, "Seeded Data Used in Evaluation",
            ["Order items", "Orders", "Customers", "Products"],
            [6320, 2500, 1200, 17],
            Inches(6.95), Inches(1.55), Inches(5.35), Inches(3.35),
            axis_max=7000, orientation="horizontal")
        add_bullet_text(s, "Reproducibility:\n- Docker build includes app, database seed scripts, and smoke checks.\n- Tested on one system: a nopCommerce-compatible MySQL database.", Inches(0.95), Inches(5.18), Inches(11.2), Inches(1.35), font_size=14.5)

        # The live demo is shown directly in the browser, without a presentation slide.

        # The detailed prompt → intent → SQL debug walkthrough remains available in
        # the prototype and appendix. It is omitted from the main final-defense
        # narrative because the Step 1 to Step 4 slides already establish this mechanism.

    def slide_evaluation_questions():
        metrics = live["metrics"]
        answered, declined = metrics["supported_answer_rate"], metrics["boundary_rejection_accuracy"]
        ran = metrics["supported_execution_validity"]["n"]
        generated = gold_alignment["denominators"]["live_sql_generated_and_executed"]
        aligned = gold_alignment["metrics"]["gold_sql_semantic_alignment"]
        s = add_content_slide("Evaluation Track 1: 500 Natural-Language Questions")
        add_rich_text(s, ["AEGIS should answer %d of these questions and should not answer the other %d. All %d ran through the live model."
                          % (answered["of"], declined["of"], metrics["parser_success"]["of"])],
                      0.72, 1.76, 11.88, 0.4, font_size=18)
        rows = [
            ("Parser produced a typed intent", _metric(live, "parser_success"),
             "The model returned a usable form every time."),
            ("Supported questions answered", _metric(live, "supported_answer_rate"),
             "%d stopped before any SQL was built." % (answered["of"] - answered["n"])),
            ("Generated SQL executed", "%d/%d (%.1f%%)" % (ran, generated, 100.0 * ran / generated),
             "Every generated query ran on MySQL."),
            ("Intent matched the expected answer", _metric(live, "supported_intent_exact"),
             "Every field equal to the expected intent."),
            ("Gold SQL semantic alignment", _gold_metric(gold_alignment, "gold_sql_semantic_alignment"),
             "%d differed, mostly in the row limit." % (aligned["of"] - aligned["n"])),
            ("Out-of-scope questions declined", _metric(live, "boundary_rejection_accuracy"),
             "%d rejected and %d clarified. None was answered."
             % (metrics["boundary_rejected"]["n"], metrics["boundary_clarified"]["n"])),
        ]
        tbl = s.shapes.add_table(len(rows) + 1, 3, Inches(0.72), Inches(2.24), Inches(11.88), Inches(3.22)).table
        for i, width in enumerate([4.3, 2.28, 5.3]):
            tbl.columns[i].width = Inches(width)
        add_header_row(tbl, ["End-to-end measure", "Result", "What it shows"], size=16)
        for row in tbl.rows:
            row.height = Inches(0.46)
        for r, row in enumerate(rows, start=1):
            main = row[0].startswith("Gold SQL")
            for c, text in enumerate(row):
                set_cell(tbl.cell(r, c), text, size=17, bold=main or c == 1,
                         align=PP_ALIGN.CENTER if c == 1 else PP_ALIGN.LEFT,
                         fill=(RGBColor(0xF5, 0xF7, 0xFB) if r % 2 == 0 else None))
        style_table(tbl, margin_left=0.1, margin_right=0.1, margin_top=0.02, margin_bottom=0.02)
        add_rich_text(s, [[("Gold SQL semantic alignment ", True, primary_color),
                           ("compares each generated query with a reference query written separately: metric, grain, joins, "
                            "filters, time window, grouping, projection, ordering and limit.", False)]],
                      0.72, 5.56, 11.88, 0.6, font_size=15)
        add_plain_line(s, "%d of the %d generated queries had the same meaning as the Gold SQL. We did this review ourselves."
                       % (aligned["n"], aligned["of"]), font_size=15)

    def slide_evaluation_reports():
        s = add_content_slide("Evaluation Track 2: 20 Reference Reports")
        add_bullet_text(
            s,
            "Where possible, references follow nopCommerce 5.00.0 reporting rules; some use definitions set for this study.",
            Inches(0.85), Inches(1.44), Inches(11.6), Inches(0.45), font_size=14, min_font_size=14)
        suite_line = (f"{suite['reproduced']}/{suite['total']}" if suite else "not measured")
        diff_line = (f"{diff['matched']}/{diff['total']} ({diff['accuracy']:.1f}%)" if diff else "not measured")
        tbl = s.shapes.add_table(3, 3, Inches(0.85), Inches(2.02), Inches(11.5), Inches(1.52)).table
        for i, w in enumerate([3.6, 2.2, 5.7]):
            tbl.columns[i].width = Inches(w)
        add_header_row(tbl, ["Check", "Result", "What it does and does not show"], size=12.5)
        rows = [
            ["Report reached an answer\nand compiled to SQL", suite_line,
             "Coverage of the report shape. Not correctness — several once passed this while silently wrong."],
            ["Result set matched the\nreference query", diff_line,
             "The check that tests the claim: same database, same rows, same values."],
        ]
        for r, row in enumerate(rows, start=1):
            for c, text in enumerate(row):
                set_cell(tbl.cell(r, c), text, size=12.5, bold=(c == 1),
                         align=PP_ALIGN.CENTER if c == 1 else PP_ALIGN.LEFT,
                         fill=(RGBColor(0xF5, 0xF7, 0xFB) if r % 2 == 0 else None))
        style_table(tbl, margin_left=0.06, margin_right=0.06, margin_top=0.025, margin_bottom=0.025)
        add_flat_box(s, "The five reports that did not match, and why", Inches(0.85), Inches(3.72), Inches(11.5), Inches(0.48), soft_green, primary_color, font_size=13)
        # Read from the differential artifact. Typed by hand, this table once
        # listed a report that had matched and left out one that had not.
        rows = _report_mismatches(diff)
        tbl = s.shapes.add_table(len(rows) + 1, 2, Inches(0.85), Inches(4.27), Inches(11.5), Inches(1.6)).table
        tbl.columns[0].width = Inches(4.6)
        tbl.columns[1].width = Inches(6.9)
        add_header_row(tbl, ["Difference", "Reports affected"], size=12.5)
        for r, row in enumerate(rows, start=1):
            for c, text in enumerate(row):
                set_cell(tbl.cell(r, c), text, size=12.5, bold=False,
                         fill=(RGBColor(0xF5, 0xF7, 0xFB) if r % 2 == 0 else None))
        style_table(tbl, margin_left=0.07, margin_right=0.07, margin_top=0.035, margin_bottom=0.035)
        add_plain_line(s, "15 reports matched fully. Where the customer label differed, the check stopped there, so those values stay unconfirmed.")

    def slide_limitations():
        s = add_content_slide("Current Limitations and Boundaries")
        add_bullet_text(
            s,
            "- The prototype is evaluated on one nopCommerce deployment using MySQL; it does not establish cross-domain generality.\n"
            "- The semantic layer is finite: telemetry, campaign attribution, sentiment, forecasting, churn, and other undeclared concepts cannot be answered.\n"
            "- The compiler is deterministic, but intent extraction still depends on the configured LLM and may misread vague language.\n"
            "- Database result-set verification covers 20 standard reports; the 421 Gold SQL review is static and author-led.\n"
            "- Widget persistence is prototype-level, and role-based permission rewriting is demonstrated rather than evaluated.",
            Inches(1.1), Inches(1.58), Inches(11.1), Inches(4.95), font_size=18, min_font_size=16, line_spacing=1.08)

    def slide_conclusion():
        answered = live["metrics"]["supported_answer_rate"]
        aligned = gold_alignment["metrics"]["gold_sql_semantic_alignment"]
        s = add_content_slide("Conclusion")
        add_bullet_text(
            s,
            "- The LLM only extracts the intent. Application code builds the SQL.\n"
            "- The semantic layer holds the approved metrics, dimensions, joins, filters and time rules.\n"
            "- Unclear or unsupported requests are clarified or rejected, and no SQL is built for them.\n"
            f"- In the live benchmark, {answered['n']} of {answered['of']} supported questions were answered, and "
            f"{aligned['n']} of the {aligned['of']} generated queries aligned with the Gold SQL.\n"
            f"- In the report comparison, {diff['matched']} of {diff['total']} result sets matched the reference queries.\n"
            "- A query can run and still have the wrong meaning, so the two were checked separately.",
            Inches(1.1), Inches(1.72), Inches(11.1), Inches(4.8), font_size=18, min_font_size=16, line_spacing=1.08)

    def slide_future_work():
        s = add_content_slide("Future Work")
        add_bullet_text(
            s,
            "- Evaluate AEGIS on another e-commerce or operational system by defining a new semantic layer.\n"
            "- Add PostgreSQL and SQL Server compiler modules.\n"
            "- Collect natural-language questions from store owners or administrators and use independent annotation.\n"
            "- Extend database result-set comparison beyond the 20 standard reports.\n"
            "- Improve clarification for ambiguous requests and add approved concepts for new reporting needs.\n"
            "- Move widgets to transactional storage and enforce deployment-specific role and row-security rules.",
            Inches(1.1), Inches(1.58), Inches(11.1), Inches(4.95), font_size=18, min_font_size=16, line_spacing=1.08)

    def slide_references():
        s = add_content_slide("References")
        # Full citations remain on one slide; use the whole clear content area and
        # compact paragraph spacing so the selected 16 pt text stays readable.
        refs_box = s.shapes.add_textbox(Inches(0.8), Inches(1.52), Inches(11.75), Inches(5.22))
        refs_tf = refs_box.text_frame
        refs_tf.word_wrap = True
        references = [
            "[1] Li, F., & Jagadish, H. V. (2014). Constructing an interactive natural language interface for relational databases. PVLDB.",
            "[2] Narechania, A., Srinivasan, A., & Stasko, J. (2021). nl4dv: A toolkit for generating analytic specifications from natural language. IEEE TVCG.",
            "[3] Wang, B., Shin, R., Liu, X., Polozov, O., & Richardson, M. (2020). RAT-SQL: Relation-aware schema encoding and linking for text-to-SQL parsers. ACL.",
            "[4] Scholak, T., Schucher, N., & Bahdanau, D. (2021). PICARD: Parsing incrementally for constrained auto-regressive decoding. EMNLP.",
            "[5] Shalaan, H. S. et al. (2025). G-SQL: A schema-aware and rule-guided approach for robust natural language to SQL translation. IEEE Access.",
            "[6] Su, X. et al. (2026). A robust natural language text-to-SQL generation framework with dynamic strategies based on LLMs. Scientific Reports.",
            "[7] nopSolutions. nopCommerce open-source e-commerce platform. GitHub repository.",
        ]
        for i, ref_text in enumerate(references):
            p = refs_tf.paragraphs[0] if i == 0 else refs_tf.add_paragraph()
            run = p.add_run()
            run.text = ref_text
            run.font.name = TEMPLATE_FONT
            run.font.size = Pt(16)
            run.font.color.rgb = BODY_COLOR
            _set_hanging_indent(p, 0.3, -0.3)
            p.space_after = Pt(3)
            p.line_spacing = 0.92

    def slide_thank_you():
        s = add_content_slide("Thank You & Discussion")
        qa = s.shapes.add_textbox(Inches(1), Inches(2.6), Inches(11.3), Inches(2))
        qtf = qa.text_frame
        p1 = qtf.paragraphs[0]
        p1.text = "THANK YOU!"
        p1.alignment = PP_ALIGN.CENTER
        p1.font.size = Pt(36)
        p1.font.name = TEMPLATE_FONT
        p1.font.bold = True
        p1.font.color.rgb = primary_color
        p2 = qtf.add_paragraph()
        p2.text = "Questions & Final Defense Discussion"
        p2.alignment = PP_ALIGN.CENTER
        p2.font.size = Pt(20)
        p2.font.name = TEMPLATE_FONT
        p2.font.italic = True
        p2.font.color.rgb = RGBColor(70, 70, 70)

    def slide_backup_filter():
        case = _live_case("NQ319")
        condition = case["parsed_intent"]["filters"][0]
        sql = ["SELECT p.Name AS `Product Name`,",
               "       p.StockQuantity AS `Stock Qty`,",
               "       p.ApprovedTotalReviews AS `Reviews`",
               "FROM `Product` p",
               "WHERE 1=1 AND p.Price > @p0 AND p.Deleted = 0",
               "LIMIT 100"]
        _same_sql(" ".join(sql), case["sql"])
        s = add_content_slide("Backup: How a Filter Value Is Handled")
        add_rich_box(s, [[("Question:  ", True, primary_color), ("“%s”" % case["prompt"], False)]], 0.72, 1.85, 11.88, 0.58, white, font_size=17)
        add_walk_table(s, [
            ["Stage", "Recorded value"],
            ["Filter in the form", "field: %(field)s,  operator: %(operator)s,  value: %(value)s" % condition],
            ["Compiled SQL", sql],
            ["Bound separately", "@p0 = %s" % condition["value"]],
            ["Result", "%d rows" % case["row_count"]],
        ], 0.72, 2.7, [2.7, 9.18], [0.4, 0.45, 1.65, 0.45, 0.45], code_columns=(1,))
        add_plain_line(s, "The user’s value travels beside the SQL, not inside it.", font_size=15)

    def slide_backup_architecture():
        s = add_content_slide("Backup: Proposed AEGIS Architecture")
        fig = os.path.join(figures_dir, 'figure-03-architecture-pipeline.png')
        if os.path.exists(fig):
            add_fit_picture(s, fig, Inches(0.68), Inches(1.2), Inches(12.0), Inches(4.72))
        add_bullet_text(
            s,
            "The LLM stops after intent extraction. The remaining stages validate the intent, bind it to approved definitions, compile read-only SQL, execute it, and present the result.",
            Inches(0.85), Inches(5.98), Inches(11.5), Inches(0.76), font_size=12.5)

    def slide_backup_intent_boundary():
        # The earlier slide listed "output_shape", which is not an intent field,
        # and a question that was never run. NQ165 is the recorded equivalent.
        case = _live_case("NQ165")
        intent = {key: case["parsed_intent"][key] for key in ("intent_class", "metric_term", "dimension_term")}
        s = add_content_slide("Backup: Intent Extraction Boundary")
        add_flat_box(s, "1. User asks a business question", Inches(0.72), Inches(1.46), Inches(3.15), Inches(0.62), light_blue, primary_color, font_size=13)
        add_bullet_text(
            s,
            "Example:\n" + case["prompt"],
            Inches(0.9), Inches(2.24), Inches(2.9), Inches(1.45),
            font_size=15,
            line_spacing=1.0,
        )
        add_flat_box(s, "2. Prompt exposes approved vocabulary", Inches(4.25), Inches(1.46), Inches(3.65), Inches(0.62), light_blue, primary_color, font_size=12.6)
        add_bullet_text(
            s,
            "Vocabulary excerpt:\n- Metrics: revenue, order_count, avg_order_value\n- Dimensions: order_status, category_name, country_name\n- Task classes: kpi, ranking, trend, segment",
            Inches(4.32), Inches(2.2), Inches(3.45), Inches(2.05),
            font_size=10.7,
            line_spacing=0.9,
            min_font_size=14,
        )
        add_flat_box(s, "3. LLM returns an Intent Object", Inches(8.62), Inches(1.46), Inches(3.5), Inches(0.62), soft_green, primary_color, font_size=12.8)
        add_sql_box(
            s,
            json.dumps(intent, indent=2),
            Inches(8.62), Inches(2.2), Inches(3.8), Inches(1.68),
            font_size=11,
        )
        for x1, y1, x2, y2 in [
            (3.87, 1.77, 4.25, 1.77),
            (7.9, 1.77, 8.62, 1.77),
        ]:
            line = s.shapes.add_connector(1, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
            line.line.color.rgb = primary_color
            line.line.width = Pt(2)
        tbl = s.shapes.add_table(3, 3, Inches(0.88), Inches(4.5), Inches(11.25), Inches(1.42)).table
        tbl.columns[0].width = Inches(2.45)
        tbl.columns[1].width = Inches(4.1)
        tbl.columns[2].width = Inches(4.7)
        add_header_row(tbl, ["Stage", "Allowed", "Not allowed"], size=14)
        boundary_rows = [
            ["LLM", "Choose approved ids from vocabulary", "Raw SQL, joins, table names, writes"],
            ["AEGIS", "Bind ids to semantic definitions", "Unknown ids, silent fallback, unsafe execution"],
        ]
        for r, row in enumerate(boundary_rows, start=1):
            for c, value in enumerate(row):
                set_cell(tbl.cell(r, c), value, size=14, bold=(c == 0), align=PP_ALIGN.CENTER if c == 0 else PP_ALIGN.LEFT, fill=(RGBColor(0xF5, 0xF7, 0xFB) if r % 2 == 0 else None))
        style_table(tbl, margin_left=0.04, margin_right=0.04, margin_top=0.015, margin_bottom=0.015)
        add_plain_line(s, "The model picks names from a list we wrote. It never sees a table name, and never writes SQL.")

    def slide_backup_intent_to_sql():
        # 14b — the step the audience keeps asking about: how the intent object
        # actually turns into SQL. The answer is deliberately unglamorous -- two
        # dictionary lookups and a graph walk -- and saying so is the point: there
        # is no generation step to be confused about. Every string is from a real
        # compile of "product revenue by category".
        s = add_content_slide("Backup: How the Intent Becomes SQL")
        add_flat_box(s, "The model returns only a typed intent",
                     Inches(0.72), Inches(1.42), Inches(5.65), Inches(0.5), soft_green, primary_color, font_size=13)
        add_sql_box(
            s,
            '{\n  "intent_class": "segment",\n  "metric_term": "line_item_revenue",\n  "dimension_term": "category_name"\n}',
            Inches(0.78), Inches(2.0), Inches(5.6), Inches(1.28), font_size=11.5)
        add_flat_box(s, "The semantic layer: a file mapping each approved id to SQL",
                     Inches(0.72), Inches(3.5), Inches(5.65), Inches(0.5), light_blue, primary_color, font_size=13)
        add_sql_box(
            s,
            'line_item_revenue  ->  SUM(oi.PriceExclTax)\n'
            'category_name      ->  c.Name\n'
            'revenue            ->  SUM(COALESCE(o.OrderTotal, 0))',
            Inches(0.78), Inches(4.08), Inches(5.6), Inches(1.25), font_size=11.0)
        add_bullet_text(
            s,
            "The compiler builds the query without the model:\n"
            "- Pick a fixed template from the intent_class.\n"
            "- Replace each approved id with its SQL fragment.\n"
            "- Resolve the joins by graph search over a fixed graph.\n"
            "- Bind filter values as parameters; scan for forbidden patterns.",
            Inches(6.65), Inches(1.42), Inches(5.95), Inches(2.55), font_size=16, min_font_size=14, line_spacing=1.0)
        add_sql_box(
            s,
            'SELECT c.Name AS label, SUM(oi.PriceExclTax) AS value\n'
            'FROM `Order` o\n'
            'LEFT JOIN `OrderItem` oi ON o.Id = oi.OrderId\n'
            'LEFT JOIN `Product` p ON oi.ProductId = p.Id\n'
            'LEFT JOIN `Product_Category_Mapping` pcm ON p.Id = pcm.ProductId\n'
            'LEFT JOIN `Category` c ON pcm.CategoryId = c.Id\n'
            'WHERE 1=1 AND o.Deleted = 0 AND p.Deleted = 0\n'
            'GROUP BY c.Name  ORDER BY value DESC  LIMIT 100',
            Inches(6.65), Inches(4.18), Inches(5.95), Inches(1.9), font_size=10.5)
        add_plain_line(s, "Every blank is a lookup in that file or a walk over a fixed graph, so the same intent always compiles to the same SQL.",
                       top_inches=6.34, font_size=13)

    def slide_backup_business_rules():
        # The longer text of the Business Rules slide, set in one weight.
        s = add_content_slide(
            "Backup: Business Rules in Detail")
        add_rich_text(s, ["The compiler does not merely connect tables. It enforces approved business rules before any query is executed."],
                      0.72, 1.74, 11.88, 0.36, font_size=15)

        card_lefts = [0.72, 4.76, 8.80]
        card_width = Inches(3.8)
        card_top = Inches(2.14)
        card_specs = [
            (
                "1. Match the metric to the analysis level", light_blue,
                "Every measure has a level: order, item, customer, or product.\n\n"
                "The compiler uses a measure at the same level as the requested breakdown.\n\n"
                "This prevents one total from being repeated across several rows."
            ),
            (
                "2. Apply mandatory conditions", soft_green,
                "When the resolved path uses Order, Product, or Customer, their deleted rows are excluded automatically.\n\n"
                "Rule: platform predicates are attached by table, not remembered from the question.\n\n"
                "Why: the LLM cannot omit a required business condition."
            ),
            (
                "3. Use approved time and identity", light_blue,
                "“Customers registered this month” uses the customer registration date—not an order date.\n\n"
                "Customer names may be shown; grouping uses customer ID.\n\n"
                "Why: correct period and no merging of different people with the same name."
            ),
        ]
        for x, (heading, fill, body) in zip(card_lefts, card_specs):
            add_flat_box(s, heading, Inches(x), card_top, card_width, Inches(0.5), fill, primary_color, font_size=12.4)
            panel = add_rich_box(s, body.split("\n\n"), x, 2.72, 3.8, 3.45, white,
                                 font_size=16, align=PP_ALIGN.LEFT, space_after=8)
            panel.text_frame.vertical_anchor = MSO_ANCHOR.TOP
            panel.text_frame.margin_top = Inches(0.12)
            panel.text_frame.margin_left = panel.text_frame.margin_right = Inches(0.15)
        add_plain_line(
            s,
            "Metrics, joins, filters, time anchors, grouping, and limits are declared once—then enforced consistently for every question.",
            top_inches=6.27, font_size=12.6)

    def slide_backup_conclusion():
        s = add_content_slide("Backup: Conclusion in Full")
        conclusion_box = s.shapes.add_textbox(Inches(1.1), Inches(1.68), Inches(11.0), Inches(4.7))
        conclusion_tf = conclusion_box.text_frame
        conclusion_tf.word_wrap = True
        conclusion_tf.vertical_anchor = MSO_ANCHOR.TOP
        conclusion_text = (
            "AEGIS separates language understanding from SQL authority: the LLM returns typed intent, while deterministic components construct and execute read-only SQL. "
            "Its semantic layer makes approved metrics, dimensions, joins, filters, time rules, and output contracts explicit for each deployment. "
            "The nopCommerce prototype shows bounded natural-language analytics in practice: unsupported or ambiguous requests can be clarified or rejected instead of being silently mapped to a plausible query.\n\n"
            "The evaluation provides two evidence tracks. In the live benchmark, 421 of 425 supported prompts reached ANSWER and execution, and 391 of 421 generated SQL statements aligned in the static Gold SQL review. "
            "In the comparison with 20 reference reports, 15 result sets matched. Together, these results show a controlled architecture for safe, auditable analytics over approved business definitions—not an unrestricted text-to-SQL engine."
        )
        for i, paragraph_text in enumerate(conclusion_text.split("\n\n")):
            p = conclusion_tf.paragraphs[0] if i == 0 else conclusion_tf.add_paragraph()
            p.text = paragraph_text
            p.font.name = TEMPLATE_FONT
            p.font.size = Pt(19)
            p.font.color.rgb = BODY_COLOR
            p.line_spacing = 1.15
            p.space_after = Pt(18)

    DECK = [
        slide_title,
        slide_outline,
        slide_introduction,
        slide_problem_statement,
        slide_idea_in_one_picture,
        slide_literature_review,
        slide_objectives,
        slide_methodology,
        slide_architecture,
        slide_semantic_layer,
        slide_step1_form,
        slide_step2_meaning,
        slide_step3_sql,
        slide_step4_result,
        slide_step5_reuse,
        slide_no_answer,
        slide_compiler_method,
        slide_business_rules,
        slide_prototype,
        slide_evaluation_questions,
        slide_evaluation_reports,
        slide_limitations,
        slide_conclusion,
        slide_future_work,
        slide_references,
        slide_thank_you,
        # Backup slides, shown only if a question calls for them.
        slide_backup_filter,
        # Earlier versions of slides that the main flow now shows more simply.
        slide_output_generation,
        slide_backup_architecture,
        slide_backup_intent_boundary,
        slide_backup_intent_to_sql,
        slide_backup_business_rules,
        slide_backup_conclusion,
    ]
    for build_slide in DECK:
        build_slide()

    # Geometry is settled here, after every slide has been populated: move each
    # content stack clear of the header band, then re-measure the finished deck.
    for idx, slide in enumerate(prs.slides, start=1):
        if idx == 1:
            continue  # the title slide has its own full-bleed layout
        enforce_content_band(slide, idx)

    footer_names = ('Date Placeholder 3', 'Footer Placeholder 4', 'Slide Number Placeholder 5',
                    'Rectangle 2', 'Rectangle 6', 'Rectangle 10', 'TextBox 14')
    band_top_emu = Inches(FOOTER_BAND_TOP_INCHES)
    for idx, slide in enumerate(prs.slides, start=1):
        for shape in slide.shapes:
            if shape.name in footer_names or shape.top is None or shape.height is None:
                continue
            bottom = shape.top + shape.height
            if bottom > band_top_emu:
                OVERFLOW_WARNINGS.append(
                    "slide %d: shape %r extends to %.2f\", past the %.2f\" footer band"
                    % (idx, shape.name, bottom / 914400, FOOTER_BAND_TOP_INCHES))

    band_problems = verify_content_band(prs)

    copy_paragraph_fonts_to_runs(prs)
    prs.save(output_path)
    print(f"Successfully generated final-defense presentation: {output_path}")
    if BAND_ADJUSTMENTS:
        print(f"\n{len(BAND_ADJUSTMENTS)} slide(s) moved clear of the header band:")
        for note in BAND_ADJUSTMENTS:
            print(f"  - {note}")
    if OVERFLOW_WARNINGS:
        print(f"\n{len(OVERFLOW_WARNINGS)} layout warning(s):")
        for warning in OVERFLOW_WARNINGS:
            print(f"  - {warning}")
    if band_problems:
        print(f"\n{len(band_problems)} band/fit problem(s) remaining:")
        for problem in band_problems:
            print(f"  - {problem}")
    if not (OVERFLOW_WARNINGS or band_problems):
        print("Layout check: every content shape clears both bands and its text fits.")
    return output_path


if __name__ == '__main__':
    # python docs/scripts/generate_riaz_presentation.py [--pdf]
    deck_path = create_presentation()
    if '--pdf' in sys.argv[1:]:
        export_pdf(deck_path)
