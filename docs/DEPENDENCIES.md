# Dependency and license review

The original Next Lot implementation, synthetic fixture generator/data, product captures and documentation are MIT. No previous private project source was copied into this project. Standard framework configuration follows already verified local conventions.

Python and npm runtime dependencies are recorded at exact installed versions in [DEPENDENCY_INVENTORY.json](DEPENDENCY_INVENTORY.json). Python runtime and development locks include distribution hashes. npm's lock includes exact versions and package integrity values. Install from these locks, not unbounded requirements inputs.

React, React DOM, Scheduler and Phosphor React icons retain their MIT notices in [THIRD_PARTY_NOTICES.txt](../THIRD_PARTY_NOTICES.txt), which accompanies the public browser build. Development tools retain their own npm package licenses, including Apache-2.0 for TypeScript/Playwright; they are not presented as original Next Lot code.

NumPy and SciPy are not described as MIT. Their distributed wheel notices include BSD/MIT and other bundled-runtime terms, including GCC runtime exception notices and LGPL notices where applicable. The full installed Python runtime metadata notices are retained in the same notices file. This source release contains dependency declarations and those notices, **not dependency binaries or modified vendored libraries**. Their upstream wheel distributions and installed licenses remain authoritative for each platform.

The application has no paid fonts, stock photos, scraped datasets, model weights, proprietary solver, customer records or private connector credentials. Charts use actual controlled inputs; screenshots show the actual local application. No external generated product image is presented as working software.

The installed frontend dependency audit reported zero known vulnerabilities at preparation time. This is a bounded observation, not a security certification or guarantee about future advisories.
