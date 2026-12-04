.PHONY: verify
verify:
	python3 -B scripts/verify.py
	python3 -B scripts/verify_docs.py
	python3 -B scripts/validate_wait_conformance_manifest.py
	python3 -B scripts/validate_ingress_diagnostic_registry.py
	python3 -B scripts/verify_sr031_source_bundle.py
	python3 -B -m unittest discover -s tests -p 'test_verify_docs.py'
	python3 -B -m unittest discover -s tests -p 'test_mas_initial_ingress_contract.py'
	python3 -B -m unittest discover -s tests -p 'test_mas_lifecycle_procedures.py'
	python3 -B -m unittest discover -s tests -p 'test_ca_sl_160_lifecycle_skills.py'
	python3 -B -m unittest discover -s tests -p 'test_ca_sl_160_publisher.py'
	python3 -B -m unittest discover -s tests -p 'test_sr031_source_bundle.py'
	python3 -B -m unittest discover -s tests -p 'test_sr031_schema_only_package.py'
	python3 -B -m unittest discover -s tests -p 'test_sr031_compiler_bridge_fixture.py'
	python3 -B -m unittest discover -s tests -p 'test_sr031_committed_lock.py'
	python3 -B -m unittest discover -s tests -p 'test_sr031_release_workflow.py'
