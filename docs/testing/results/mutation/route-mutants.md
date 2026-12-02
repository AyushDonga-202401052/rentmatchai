| ID | File | Mutation | Result | First failing test |
|---|---|---|---|---|
| RM-01 | `properties.py` | list: status filter inverted | killed | `tests/test_properties.py::test_list_shows_only_published_by_default` |
| RM-02 | `properties.py` | list: city filter needs exact match | killed | `tests/test_properties.py::test_list_city_filter_is_partial_and_case_insensitive` |
| RM-03 | `properties.py` | list: min budget >= changed to > | killed | `tests/test_properties.py::test_list_type_and_budget_filters` |
| RM-04 | `properties.py` | list: max budget <= changed to < | killed | `tests/test_properties.py::test_list_type_and_budget_filters` |
| RM-05 | `properties.py` | list: skip (offset) ignored | killed | `tests/test_properties.py::test_list_pagination` |
| RM-06 | `properties.py` | my listings: other owners' listings returned | killed | `tests/test_properties.py::test_mine_returns_all_my_listings_in_any_status` |
| RM-07 | `properties.py` | create: saved as draft instead of published | killed | `tests/test_properties.py::test_create_property_is_published_and_owned_by_me` |
| RM-08 | `properties.py` | details: 404 check removed | killed | `tests/test_properties.py::test_get_unknown_property` |
| RM-09 | `properties.py` | edit: owner check removed | killed | `tests/test_properties.py::test_update_by_someone_else_is_forbidden` |
| RM-10 | `properties.py` | delete: owner check removed | killed | `tests/test_properties.py::test_delete_by_someone_else_is_forbidden` |
| RM-11 | `profile.py` | profile: role not returned | killed | `tests/test_profile.py::test_get_profile_includes_role` |
| RM-12 | `profile.py` | edit profile: first name ignored | killed | `tests/test_profile.py::test_update_profile_changes_only_given_fields` |
| RM-13 | `profile.py` | change password: current password check inverted | killed | `tests/test_profile.py::test_change_password_success` |
| RM-14 | `profile.py` | change password: same-password check removed | killed | `tests/test_profile.py::test_change_password_rejections[Passw0rd123-Passw0rd123-400-New` |
| RM-15 | `profile.py` | change password: old password saved again | killed | `tests/test_profile.py::test_change_password_success` |
| RM-16 | `profile.py` | change password: Google-only check removed | killed | `tests/test_profile.py::test_change_password_google_only_account` |
| RM-17 | `profile.py` | preferences: city never saved | killed | `tests/test_profile.py::test_preferences_create_then_partial_update` |
| RM-18 | `profile.py` | preferences: another user's row read | killed | `tests/test_profile.py::test_preferences_create_then_partial_update` |
| RM-19 | `auth.py` | register: duplicate email check removed | killed | `tests/test_auth.py::test_register_otp_cannot_be_reused` |
| RM-20 | `auth.py` | register: OTP 'verified' check removed | killed | `tests/test_auth.py::test_register_without_verified_otp` |
| RM-21 | `auth.py` | register: chosen role ignored | killed | `tests/test_auth.py::test_register_full_flow_creates_user_role_and_consumes_otp` |
| RM-22 | `auth.py` | login: inactive check removed | killed | `tests/test_auth.py::test_login_inactive_account` |
| RM-23 | `auth.py` | google: other-Google-account conflict check removed | killed | `tests/test_auth.py::test_google_email_linked_to_another_google_account` |
| RM-24 | `auth.py` | google: email_verified not checked | killed | `tests/test_auth.py::test_google_token_without_verified_email_or_sub[info0]` |
| RM-25 | `auth.py` | google: missing client id not checked | killed | `tests/test_auth.py::test_google_without_client_id_configured` |
| RM-26 | `auth.py` | forgot password: inactive accounts get a code | killed | `tests/test_forgot_password.py::test_forgot_password_unknown_and_inactive_accounts_return_generic_200` |
| RM-27 | `auth.py` | reset password: new hash not saved | killed | `tests/test_auth.py::test_forgot_password_full_flow` |
| RM-28 | `auth.py` | send signup OTP: cooldown skipped | killed | `tests/test_auth.py::test_send_email_otp_twice_quickly_hits_the_cooldown` |
| RM-29 | `auth.py` | register: old OTPs not used up | killed | `tests/test_auth.py::test_register_full_flow_creates_user_role_and_consumes_otp` |
| RM-30 | `ai_search.py` | history: other users' sessions listed | killed | `tests/test_ai_search.py::test_ai_search_query_and_history_crud_end_to_end` |
| RM-31 | `ai_search.py` | clear history: deletes everyone's sessions | killed | `tests/test_ai_search_unit.py::test_api_history_search_and_clear` |
| RM-32 | `ai_search.py` | query: user's min match score ignored | killed | `tests/test_ai_search.py::test_min_match_score_defaults_to_50_and_supports_custom_threshold` |
| RM-33 | `ai_search.py` | history: oldest first instead of newest | killed | `tests/test_ai_search_unit.py::test_api_history_is_newest_first` |
| RM-34 | `ai_search.py` | history search: only title searched | killed | `tests/test_ai_search_unit.py::test_api_history_search_and_clear` |

34 / 34 killed
