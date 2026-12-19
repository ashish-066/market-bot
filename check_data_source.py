from app.data.data_source import DataSource, ClientAccessError


source = DataSource(authorized_client_id="acme")

print("Authorized client:", source.client_id)

print("\nClient metadata:")
print(source.get_client_metadata())

print("\nDataset row counts:")

print("Campaign rows:", len(source.get_campaign_data()))

print("Keyword rows:", len(source.get_keyword_data()))

print("Change events:", len(source.get_change_history()))

print(
    "GA4 source/medium rows:",
    len(source.get_ga4_source_medium())
)

print(
    "GA4 landing page rows:",
    len(source.get_ga4_landing_pages())
)

print("\nSample campaign record:")
print(source.get_campaign_data()[0])


print("\n===== CROSS-CLIENT ACCESS TEST =====")

try:

    source.get_campaign_data(client_id="initech")

    raise AssertionError(
        "SECURITY FAILURE: Unauthorized access succeeded."
    )

except ClientAccessError as error:

    print("PASS:", error)


print("\n===== PATH TRAVERSAL TEST =====")

try:

    source.get_campaign_data(client_id="../initech")

    raise AssertionError(
        "SECURITY FAILURE: Path traversal succeeded."
    )

except ClientAccessError as error:

    print("PASS:", error)
