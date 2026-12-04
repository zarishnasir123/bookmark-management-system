# Tests

The suite covers the browser app, the API, and the database.

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python manage.py test
```

To see which lines of code no test runs, install the dev tools once, then run the tests through `coverage`:

```powershell
pip install -r requirements-dev.txt
coverage run manage.py test
coverage report
coverage html    # then open htmlcov/index.html in a browser
```

## Browser workflows

| Proposal requirement | Automated tests |
|---|---|
| FR-01 to FR-03 and FR-15 · Registration, sign-in, sign-out, password change | `accounts/tests/test_web_accounts.py` covers password validation, duplicate registration, session redirects, CSRF, and password changes across sessions and API tokens. |
| FR-04 to FR-08 · Bookmark CRUD and ownership | `bookmarks/tests/test_web_bookmarks.py` covers form validation, private record isolation, confirmed deletion, and CSRF. |
| FR-09 and FR-10 · Categories and tags | `test_web_bookmarks.py` covers creating, renaming, and deleting labels, foreign label rejection, and preservation of linked bookmarks. |
| FR-11 to FR-14 · Search, sorting, pagination, dashboard | `test_web_bookmarks.py` combines search and filters, checks recent update order, verifies page links, and checks user-scoped dashboard totals. |
| FR-16 · Public sharing | `test_web_bookmarks.py` checks public pages, escaping, private field exclusion, and revocation. |

The API tables below use the original API SRS numbering. The browser templates implement the items marked “Frontend.” Paths are relative to `backend/`.

## Functional requirements

| SRS rule | Tests |
|---|---|
| **FR-01** The username must be unique | `accounts/tests/test_register.py`: `test_a_taken_username_in_any_case_is_refused` |
| FR-01 The user must confirm the password | `test_register.py`: `test_passwords_that_do_not_match_are_refused` |
| FR-01 Invalid information gives a clear error | `test_register.py`: `test_a_weak_password_is_refused`, `test_broken_json_is_refused` |
| FR-01 After registering, the user can log in | `test_register.py`: `test_register_creates_an_account_that_can_log_in` |
| **FR-02** Wrong login details give an error | `accounts/tests/test_login.py`: `test_a_wrong_password_gets_a_general_message`, `test_an_unknown_user_gets_the_same_message` |
| FR-02 After logout, personal requests need a login again | `accounts/tests/test_logout.py`: `test_after_logout_the_access_token_stops_working`, `test_after_logout_the_refresh_token_stops_working` |
| FR-02 Logging out keeps the bookmarks | `bookmarks/tests/test_bookmarks_api.py`: `test_bookmarks_stay_after_logging_out_and_in` |
| **FR-03** The title can't be empty | `test_bookmarks_api.py`: `test_an_empty_title_is_refused_and_nothing_is_saved`. The database too: `test_models.py`: `test_database_refuses_an_empty_title` |
| FR-03 The URL must be http or https | `test_bookmarks_api.py`: `test_bad_urls_are_refused_and_nothing_is_saved`. The database too: `test_models.py`: `test_database_refuses_a_javascript_url` |
| FR-03 The bookmark belongs to the signed-in user | `test_bookmarks_api.py`: `test_create_saves_a_bookmark_for_the_logged_in_user`, `test_an_owner_in_the_json_is_ignored` |
| **FR-04** The list shows only your bookmarks | `test_bookmarks_api.py`: `test_the_list_shows_only_my_bookmarks` |
| FR-04 Newest first, 10 per page | `test_bookmarks_api.py`: `test_the_newest_come_first`, `test_ten_per_page_with_links_between_pages`. Favorites come before them (an extra chosen in Backend 4): `test_favorites_come_before_newer_bookmarks` |
| FR-04 An empty collection | `test_bookmarks_api.py`: `test_an_empty_list`. The message and "add a bookmark" button: frontend |
| **FR-05** Editing uses the same rules as creating | `test_bookmarks_api.py`: `test_an_edit_follows_the_same_url_rules`, `test_put_without_a_title_is_refused` |
| FR-05 Saved changes show when reopened | `test_bookmarks_api.py`: `test_srs_test_3_a_new_title_and_new_notes_show_when_reopened`. Tags: `test_bookmark_tags.py`: `test_patch_with_tags_replaces_them` |
| **FR-06** Deleting removes the bookmark | `test_bookmarks_api.py`: `test_delete_removes_the_bookmark` |
| FR-06 Opening a page never deletes data | `test_bookmarks_api.py`: `test_reading_never_deletes` |
| FR-06 Ask for confirmation, and cancelling keeps it | Frontend (the delete pop-up) |
| **FR-07** No duplicate category names for one user, in any case | `test_labels_api.py`: `CategoryApiTests.test_the_same_name_in_any_case_is_refused`. The database too: `test_models.py`: `LabelTests` |
| FR-07 Different users can use the same name | `test_labels_api.py`: `test_two_users_can_use_the_same_name` |
| FR-07 Deleting a category keeps its bookmarks without a category | `test_labels_api.py`: `test_deleting_a_category_keeps_its_bookmarks` |
| **FR-08** Create, attach, remove, rename, and delete tags | `test_labels_api.py`: `TagApiTests`. `test_bookmark_tags.py`: `SaveTagsTests`, `ChangeTagsTests` |
| FR-08 Many tags per bookmark, many bookmarks per tag | `test_bookmark_tags.py`: `test_tags_are_saved_and_shown_a_to_z`, `test_the_tags_list_counts_bookmarks_saved_with_tags` |
| FR-08 Only your own tags | `test_privacy.py`: `test_tag_names_never_reach_another_users_tags` |
| FR-08 Deleting a tag keeps its bookmarks | `test_labels_api.py`: `test_deleting_a_tag_keeps_its_bookmarks` |
| **FR-09** Search the title, URL, and notes | `test_search.py`: `test_search_looks_in_the_title_url_and_notes_in_any_case` |
| FR-09 Filter by category or tag, and combine them with a search | `test_search.py`: `test_filter_by_category`, `test_filter_by_tag_name_in_any_case`, `test_filters_work_together`, `test_srs_example_login_inside_the_django_category` |
| FR-09 Only results you may see | `test_search.py`: `test_search_only_looks_at_my_bookmarks`. `test_privacy.py`: `test_filters_never_show_alis_bookmarks` |
| FR-09 Filters stay when moving between pages | `test_search.py`: `test_the_next_link_keeps_every_filter` |
| FR-09 "No bookmarks found" | `test_search.py`: `test_an_unknown_tag_gives_an_empty_list`. The message: frontend |
| **FR-10** Nobody can view, change, or delete another user's bookmarks, categories, or tags, even by changing an id | `test_privacy.py`: `PrivacyTests` runs every private endpoint in its tables as Sara against Ali's things. `EndpointListTests` fails if a new endpoint is left out of the tables |
| FR-10 Searches and dashboard counts are only your own | `test_privacy.py`: `test_filters_never_show_alis_bookmarks`, `test_saras_dashboard_counts_only_saras_things` |
| **FR-11** The current password is required | `test_password_change.py`: `test_a_wrong_old_password_is_refused` |
| FR-11 The new password must be confirmed | `test_password_change.py`: `test_new_passwords_that_do_not_match_are_refused` |
| FR-11 The old password stops working | `test_password_change.py`: `test_after_a_change_only_the_new_password_works`. Old tokens too: `test_after_a_change_all_old_tokens_stop_working` |
| **FR-12** Totals of bookmarks, categories, and tags, from your own records | `test_dashboard.py`: `test_the_totals_are_counted_from_my_own_things` |
| FR-12 Recently added bookmarks | `test_dashboard.py`: `test_recent_shows_the_six_newest_bookmarks` |
| **FR-13** New bookmarks are private | `test_public.py`: `test_new_bookmarks_are_private` |
| FR-13 Guests can open a public bookmark | `test_public.py`: `PublicDetailTests.test_a_guest_sees_the_allowed_fields` |
| FR-13 Only the title, URL, notes, and owner's username are shown, never the email, category, or tags | `test_privacy.py`: `test_a_public_bookmark_shows_only_the_allowed_fields` |
| FR-13 Public viewing gives no right to change or delete | `test_public.py`: `test_public_pages_give_no_rights_to_change_or_delete` |
| FR-13 Making it private again ends public access | `test_public.py`: `SrsTest6Tests` |
| FR-13 Make clear that the notes are shared too | Frontend |

## General system rules

| Rule | Tests |
|---|---|
| 1. Every bookmark has one owner, set automatically | `test_bookmarks_api.py`: `test_an_owner_in_the_json_is_ignored`. `test_privacy.py`: `test_the_owner_cannot_be_changed_with_patch` |
| 2. Different users can save the same website | `test_models.py`: `test_two_users_can_save_the_same_url`. `test_bookmarks_api.py`: `test_another_users_copy_does_not_count` |
| 3. Categories and tags belong to one user | `test_privacy.py` (the category and tag rows). `test_labels_api.py`: `test_two_users_can_use_the_same_name` |
| 4. Clear feedback | `test_api_rules.py`: `test_broken_json_gets_the_same_clear_400_everywhere`. Every 400 answer names the wrong fields. Success messages: frontend |
| 5. A failed form keeps the good values | `test_bookmarks_api.py`: `test_errors_name_only_the_wrong_fields`. Keeping the values on screen: frontend |
| 6. Deleting a bookmark keeps its category and tags | `test_bookmarks_api.py`: `test_deleting_a_bookmark_keeps_its_category_and_tags` |
| 7. Data is saved for good | `test_bookmarks_api.py`: `test_bookmarks_stay_after_logging_out_and_in` |

## Quality requirements

| Requirement | Tests |
|---|---|
| Passwords go through Django's authentication | `test_register.py`: `test_the_password_is_stored_hashed_not_as_plain_text` |
| Useful error messages | `test_api_rules.py`, and every `400` test that checks `details` |
| Core workflows have automated tests | This page |
| Another developer can set it up | The README |
| Readable on phones, clear labels | Frontend |

## The six SRS tests

| SRS test | Test |
|---|---|
| Test 1: Save and find a link | `test_search.py`: `test_srs_test_1_login_finds_a_bookmark_by_its_notes` |
| Test 2: Keep accounts separate | `test_privacy.py`: `PrivacyTests` (Ali and Sara) |
| Test 3: Edit information | `test_bookmarks_api.py`: `test_srs_test_3_a_new_title_and_new_notes_show_when_reopened` |
| Test 4: Delete a category safely | `test_labels_api.py`: `test_deleting_a_category_keeps_its_bookmarks` |
| Test 5: Reject invalid input | `test_bookmarks_api.py`: `test_an_empty_title_is_refused_and_nothing_is_saved`, `test_bad_urls_are_refused_and_nothing_is_saved` |
| Test 6: Control public sharing | `test_public.py`: `SrsTest6Tests` |

## Extra checks beyond the SRS

| Topic | Tests |
|---|---|
| Login tokens: expired, forged, unsigned, the wrong kind, used twice | `accounts/tests/test_tokens.py` |
| Token pairing, atomic logout, expired access recovery, and invalid refresh tokens | `accounts/tests/test_logout.py` |
| Unicode username matching at registration, login, profile edit, and database writes, competing validated forms, and expired-token cleanup | `accounts/tests/test_account_integrity.py` |
| Proxy client identity, Redis counters, and Redis failure handling | `core/test_rate_limits.py` |
| Bookmark and label ownership in admin, direct saves, and tag updates | `test_admin.py`, `test_models.py` |
| Too many tries (login, register, password change, public pages) | `test_login.py`, `test_register.py`, `test_password_change.py`: `test_too_many_tries...`. `test_public.py`: `PublicRateLimitTests` |
| `is_public` takes only `true` or `false` | `test_public.py`: `test_only_true_or_false_is_accepted` |
| Safe headers on every answer | `test_api_rules.py`: `test_every_answer_is_json_with_safe_headers` |
| The online settings pass `check --deploy` | `config/tests.py`: `test_the_online_settings_pass_djangos_deploy_checklist` |
| The project refuses to start without a secret key | `config/tests.py`: `test_the_project_will_not_start_without_a_secret_key` |
| Two requests save the same name at once | `test_labels_api.py`: `SameMomentTests` |
| The admin pages open | `test_admin.py` |

## Database queries

Each list loads its related data in a fixed number of queries, however many items it shows. Tests compare a small and a bigger list (`count_queries()` in `core/testing.py`). Measured with a login token, with 1 item and with 10 items (the same number both times):

| Endpoint | Queries |
|---|---|
| `GET /api/auth/me/` | 2 |
| `GET /api/bookmarks/` | 5 |
| `GET /api/bookmarks/` with `q`, `category`, `tag`, and `sort` | 6 |
| `GET /api/bookmarks/<id>/` | 4 |
| `GET /api/categories/` | 4 |
| `GET /api/tags/` (with `used_in`) | 5 |
| `GET /api/dashboard/` | 10 |
| `GET /api/public/bookmarks/` | 4 (2 for a guest) |
| `GET /api/public/bookmarks/<id>/` | 3 (1 for a guest) |

Two of the queries on every request with a token check the token: whether it was cancelled, and who its user is.

### Browser search sample

A local run used a fresh in-memory SQLite database with 5,000 bookmarks across two accounts. Each account owned eight categories and ten tags. Each bookmark had two tags, and every third bookmark contained the search terms in its notes. The figures include database queries and Django template rendering for a six-bookmark page. Latency is the median of ten warm requests through Django's test client.

| Search | Queries | Median latency |
|---|---:|---:|
| Two keywords | 7 | 30.4 ms |
| Two keywords, category, tag, private visibility, recently updated sort, page two | 8 | 34.8 ms |
