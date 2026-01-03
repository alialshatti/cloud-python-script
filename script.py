import random
import time
from google.cloud import bigtable
# Import the dedicated admin client for table operations
from google.cloud.bigtable_admin_v2 import BigtableTableAdminClient # <--- Corrected import
from google.cloud.bigtable import row
from google.cloud.bigtable.row_set import RowSet, RowRange

# --- Configuration (REPLACE WITH YOUR ACTUAL VALUES BELOW) ---
# --- IMPORTANT: Ensure there are NO leading/trailing spaces in these values ---
# Example: "my-gcp-project-12345"
project_id_actual = "project-090d92e5-edcd-4b56-81a"
# Example: "my-bigtable-instance"
instance_id_actual = "big-table-test"
# Example: "users"
table_id_actual = "users"

# This column family ID is set to "profile" to match your cbt command
column_family_id = "profile"
# -----------------------------------------------------------------------------

def generate_dummy_user_data(num_records=1000):
    """Generates a list of dictionaries with dummy user data."""
    users = []
    print(f"Generating {num_records} dummy user records...")
    for i in range(1, num_records + 1):
        # Row keys must be bytes
        row_key = f"user#{i}".encode("utf-8")
        age = str(random.randint(18, 70)).encode("utf-8")
        name = f"User_{i}".encode("utf-8")
        email = f"user{i}@example.com".encode("utf-8")

        users.append({
            "row_key": row_key,
            "age": age,
            "name": name,
            "email": email
        })
    print(f"Finished generating {num_records} records.")
    return users

def write_dummy_data_to_bigtable(project_id, instance_id, table_id, column_family_id, users_data):
    """Writes a list of user data to Bigtable."""
    # Construct the table ID for the admin client
    table_name = BigtableTableAdminClient.table_path(project_id, instance_id, table_id)

    try:
        print(f"Initializing Bigtable clients for project: '{project_id}', instance: '{instance_id}'")

        # Initialize the DATA client (for writing rows)
        data_client = bigtable.Client(project=project_id)
        data_instance = data_client.instance(instance_id)
        data_table = data_instance.table(table_id)

        # Initialize the ADMIN client (for creating column families)
        # --- CORRECTED: Simplified initialization of BigtableTableAdminClient ---
        admin_client = BigtableTableAdminClient()
        # -----------------------------------------------------------------------

        # Use the admin client to check and potentially create the column family
        try:
            table_metadata = admin_client.get_table(name=table_name, view=BigtableTableAdminClient.TableMetadataView.FULL)
            # Check if column family exists based on metadata
            if column_family_id not in table_metadata.column_families:
                print(f"Column family '{column_family_id}' not found in table '{table_id}'. Creating it...")
                admin_client.create_column_family(request={
                    "parent": table_name,
                    "column_family_id": column_family_id,
                    "column_family": {} # Empty dictionary for default settings
                })
                print(f"Column family '{column_family_id}' created successfully.")
            else:
                print(f"Column family '{column_family_id}' already exists.")
        except Exception as e:
            # If get_table fails (e.g., table not found or permission), handle it.
            print(f"Could not verify or create column family via admin client (Error: {e}). Proceeding with data write, assuming CF exists (as you created it with cbt) or will be implicitly created if allowed.")
            # Important: If the 'cbt createfamily' command was successful, the CF should exist.
            # The error here might imply that the admin_client itself might not have permissions to *get_table* metadata,
            # or it's a transient issue. The main goal is to proceed with data write if CF exists.


        rows_to_mutate = []
        for user_data in users_data:
            row_key = user_data["row_key"]
            row_obj = row.DirectRow(row_key)

            # Set cells within the specified column family
            row_obj.set_cell(column_family_id, b"age", user_data["age"])
            row_obj.set_cell(column_family_id, b"name", user_data["name"])
            row_obj.set_cell(column_family_id, b"email", user_data["email"])
            rows_to_mutate.append(row_obj)

        print(f"Writing {len(users_data)} records to Bigtable table '{table_id}'...")
        start_time = time.time()
        data_table.mutate_rows(rows_to_mutate) # Use the data_table for writing
        end_time = time.time()
        print(f"Successfully wrote {len(users_data)} dummy records to Bigtable in {end_time - start_time:.2f} seconds.")
    except Exception as e:
        print(f"Error writing data to Bigtable: {e}")
        # Re-raise the exception for more detailed stack trace if needed during debugging
        # raise

def read_dummy_data_from_bigtable(project_id, instance_id, table_id, column_family_id, num_rows_to_read=5):
    """Reads a specified number of rows from Bigtable."""
    try:
        print(f"\nInitializing Bigtable client for reading...")
        # For reading, a data client is sufficient
        client = bigtable.Client(project=project_id)
        instance = client.instance(instance_id)
        table = instance.table(table_id)

        # Create a row set to read a range of rows
        row_set = RowSet()
        row_set.add_row_range(RowRange(start_key=b"user#1", end_key=b"user#" + str(num_rows_to_read + 1).encode('utf-8')))

        print(f"Reading first {num_rows_to_read} records from Bigtable table '{table_id}':")
        rows = table.read_rows(row_set=row_set)

        found_rows_count = 0
        for bigtable_row in rows:
            found_rows_count += 1
            print(f"--- Row Key: {bigtable_row.row_key.decode('utf-8')} ---")

            # Iterate through cells within the specified column family
            if column_family_id.encode('utf-8') in bigtable_row.cells:
                for qualifier_bytes, cells in bigtable_row.cells[column_family_id.encode('utf-8')].items():
                    if cells:
                        qualifier = qualifier_bytes.decode('utf-8')
                        value = cells[0].value.decode('utf-8')
                        print(f"  {column_family_id}:{qualifier} = {value}")
            else:
                print(f"  No data found in column family '{column_family_id}' for this row.")

        if found_rows_count == 0:
            print("No rows found matching the read query.")

    except Exception as e:
        print(f"Error reading data from Bigtable: {e}")
        # raise


if __name__ == "__main__":
    # --- Make sure you have updated these placeholder values! ---
    if project_id_actual == "your-gcp-project-id" or \
       instance_id_actual == "your-bigtable-instance-id" or \
       table_id_actual == "your-bigtable-table-id":
        print("ERROR: Please update 'project_id_actual', 'instance_id_actual', and 'table_id_actual' variables in the script with your actual Bigtable details.")
    else:
        users_data = generate_dummy_user_data(1000)

        write_dummy_data_to_bigtable(project_id_actual, instance_id_actual, table_id_actual, column_family_id, users_data)

        # You can run the read function to verify some of the inserted data
        read_dummy_data_from_bigtable(project_id_actual, instance_id_actual, table_id_actual, column_family_id, 5)